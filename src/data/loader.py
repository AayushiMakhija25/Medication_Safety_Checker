"""Load external dataset content into the local SQLite database."""

from __future__ import annotations

import sqlite3

import requests

from src.data.ddi_corpus_client import DDICorpusClient
from src.data.high_priority_ddi import as_interaction_records
from src.data.openfda_client import OpenFDAClient
from src.data.rxnorm_client import RxNormClient
from src.data.sources import DATASET_SOURCES, DATASET_VERSION
from src.database.db_connection import get_connection


def _upsert_dataset_sources(connection: sqlite3.Connection) -> None:
    connection.executemany(
        """
        INSERT INTO dataset_sources (name, description, source_url, license_note, project_use)
        VALUES (:name, :description, :source_url, :license_note, :project_use)
        ON CONFLICT(name) DO UPDATE SET
            description=excluded.description,
            source_url=excluded.source_url,
            license_note=excluded.license_note,
            project_use=excluded.project_use
        """,
        DATASET_SOURCES,
    )


def _get_or_create_ingredient(
    connection: sqlite3.Connection,
    rxnorm: RxNormClient,
    name: str,
) -> int:
    normalized = name.strip()
    existing = connection.execute(
        "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
        (normalized,),
    ).fetchone()
    if existing:
        return existing[0]

    resolved = rxnorm.resolve_ingredient(normalized) or {
        "name": normalized,
        "rxcui": None,
    }
    resolved_name = resolved["name"]
    rxcui = resolved.get("rxcui")

    if rxcui:
        by_rxcui = connection.execute(
            "SELECT ingredient_id FROM ingredients WHERE rxcui = ?",
            (rxcui,),
        ).fetchone()
        if by_rxcui:
            return by_rxcui[0]

    cursor = connection.execute(
        """
        INSERT INTO ingredients (name, rxcui)
        VALUES (?, ?)
        ON CONFLICT(name) DO UPDATE SET rxcui=COALESCE(excluded.rxcui, ingredients.rxcui)
        """,
        (resolved_name, rxcui),
    )
    if cursor.lastrowid:
        return cursor.lastrowid

    row = connection.execute(
        "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
        (resolved_name,),
    ).fetchone()
    return row[0]


def _upsert_medication(
    connection: sqlite3.Connection,
    *,
    product_name: str,
    generic_name: str | None,
    ingredient_id: int | None,
    rxcui: str | None,
    strength: str | None = None,
    dosage_form: str | None = None,
    route: str | None = None,
) -> None:
    existing = connection.execute(
        """
        SELECT medication_id FROM medications
        WHERE lower(product_name) = lower(?)
           OR (rxcui IS NOT NULL AND rxcui = ?)
        """,
        (product_name, rxcui),
    ).fetchone()
    if existing:
        connection.execute(
            """
            UPDATE medications
            SET generic_name = COALESCE(?, generic_name),
                ingredient_id = COALESCE(?, ingredient_id),
                rxcui = COALESCE(?, rxcui),
                strength = COALESCE(?, strength),
                dosage_form = COALESCE(?, dosage_form),
                route = COALESCE(?, route)
            WHERE medication_id = ?
            """,
            (
                generic_name,
                ingredient_id,
                rxcui,
                strength,
                dosage_form,
                route,
                existing[0],
            ),
        )
        return

    connection.execute(
        """
        INSERT INTO medications (
            product_name, generic_name, ingredient_id, rxcui, strength, dosage_form, route
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            product_name,
            generic_name,
            ingredient_id,
            rxcui,
            strength,
            dosage_form,
            route,
        ),
    )


def _insert_interaction_rule(
    connection: sqlite3.Connection,
    *,
    ingredient_a_id: int,
    ingredient_b_id: int,
    relation: str,
    description: str | None,
    severity_if_sourced: str | None,
    source_name: str,
    source_url: str | None,
    source_record_id: str | None,
    version: str | None,
    review_status: str | None,
) -> bool:
    existing = connection.execute(
        """
        SELECT rule_id FROM interaction_rules
        WHERE source_name = ?
          AND COALESCE(source_record_id, '') = COALESCE(?, '')
          AND ingredient_a_id = ?
          AND ingredient_b_id = ?
        """,
        (source_name, source_record_id, ingredient_a_id, ingredient_b_id),
    ).fetchone()
    if existing:
        return False

    connection.execute(
        """
        INSERT INTO interaction_rules (
            ingredient_a_id, ingredient_b_id, relation, description,
            severity_if_sourced, source_name, source_url, source_record_id,
            version, review_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ingredient_a_id,
            ingredient_b_id,
            relation,
            description,
            severity_if_sourced,
            source_name,
            source_url,
            source_record_id,
            version,
            review_status,
        ),
    )
    return True


def _seed_from_rxnorm_and_openfda(
    connection: sqlite3.Connection,
    drug_names: list[str],
    rxnorm: RxNormClient,
    openfda: OpenFDAClient,
) -> dict[str, int]:
    counts = {"ingredients": 0, "medications": 0, "dosage_rules": 0}

    for name in drug_names:
        ingredient_id = _get_or_create_ingredient(connection, rxnorm, name)
        counts["ingredients"] += 1

        drugs = rxnorm.search_drugs(name, limit=3)
        if drugs:
            for drug in drugs:
                _upsert_medication(
                    connection,
                    product_name=drug["name"],
                    generic_name=name,
                    ingredient_id=ingredient_id,
                    rxcui=drug.get("rxcui"),
                )
                counts["medications"] += 1
        else:
            resolved = rxnorm.resolve_ingredient(name) or {"name": name, "rxcui": None}
            _upsert_medication(
                connection,
                product_name=resolved["name"],
                generic_name=name,
                ingredient_id=ingredient_id,
                rxcui=resolved.get("rxcui"),
            )
            counts["medications"] += 1

        try:
            label = openfda.lookup_label(name)
        except requests.RequestException:
            label = None

        if not label:
            continue

        summary = openfda.extract_dosage_summary(label)
        if summary.get("dosage_form") or summary.get("route"):
            connection.execute(
                """
                UPDATE medications
                SET dosage_form = COALESCE(dosage_form, ?),
                    route = COALESCE(route, ?)
                WHERE ingredient_id = ?
                """,
                (summary.get("dosage_form"), summary.get("route"), ingredient_id),
            )

        existing_rule = connection.execute(
            """
            SELECT dosage_rule_id FROM dosage_rules
            WHERE ingredient_id = ? AND source_url = ?
            """,
            (ingredient_id, summary["source_url"]),
        ).fetchone()
        if existing_rule:
            continue

        connection.execute(
            """
            INSERT INTO dosage_rules (
                ingredient_id, formulation, route, population_scope,
                min_value, max_value, unit, source_url, reviewed_by, active
            ) VALUES (?, ?, ?, ?, NULL, NULL, NULL, ?, ?, 1)
            """,
            (
                ingredient_id,
                summary.get("dosage_form"),
                summary.get("route"),
                summary.get("dosage_text"),
                summary["source_url"],
                "openFDA label import",
            ),
        )
        counts["dosage_rules"] += 1

    return counts


def _seed_high_priority_ddi(
    connection: sqlite3.Connection,
    rxnorm: RxNormClient,
) -> int:
    inserted = 0
    for record in as_interaction_records():
        ingredient_a_id = _get_or_create_ingredient(
            connection, rxnorm, record["drug_a"]
        )
        ingredient_b_id = _get_or_create_ingredient(
            connection, rxnorm, record["drug_b"]
        )
        if _insert_interaction_rule(
            connection,
            ingredient_a_id=ingredient_a_id,
            ingredient_b_id=ingredient_b_id,
            relation=record["relation"],
            description=record["description"],
            severity_if_sourced=record["severity_if_sourced"],
            source_name=record["source_name"],
            source_url=record["source_url"],
            source_record_id=record["source_record_id"],
            version=record["version"],
            review_status=record["review_status"],
        ):
            inserted += 1
    return inserted


def _seed_ddi_corpus_sample(
    connection: sqlite3.Connection,
    rxnorm: RxNormClient,
    *,
    sample_size: int = 25,
) -> int:
    client = DDICorpusClient()
    rows = client.fetch_rows(length=max(sample_size * 2, 40), exclude_none=True)
    inserted = 0

    for row in rows:
        if inserted >= sample_size:
            break
        drug1 = (row.get("drug1") or "").strip()
        drug2 = (row.get("drug2") or "").strip()
        if not drug1 or not drug2:
            continue

        ingredient_a_id = _get_or_create_ingredient(connection, rxnorm, drug1)
        ingredient_b_id = _get_or_create_ingredient(connection, rxnorm, drug2)
        if _insert_interaction_rule(
            connection,
            ingredient_a_id=ingredient_a_id,
            ingredient_b_id=ingredient_b_id,
            relation=row["relation"],
            description=row.get("sentence"),
            severity_if_sourced=None,
            source_name="DDI Corpus – OpenMed/DDI-Corpus-Processed",
            source_url="https://huggingface.co/datasets/OpenMed/DDI-Corpus-Processed",
            source_record_id=row.get("pair_id"),
            version=DATASET_VERSION,
            review_status="demo_unreviewed",
        ):
            inserted += 1

    return inserted


def seed_datasets(
    *,
    ddi_sample_size: int = 25,
    connection: sqlite3.Connection | None = None,
) -> dict[str, int]:
    """
    Populate dataset_sources, ingredients, medications, dosage_rules,
    and interaction_rules from the project datasets.
    """
    owns_connection = connection is None
    if owns_connection:
        connection = get_connection()

    rxnorm = RxNormClient()
    openfda = OpenFDAClient()

    try:
        _upsert_dataset_sources(connection)

        literature_pairs = as_interaction_records()
        drug_names = sorted(
            {
                *(pair["drug_a"] for pair in literature_pairs),
                *(pair["drug_b"] for pair in literature_pairs),
            }
        )

        rxnorm_counts = _seed_from_rxnorm_and_openfda(
            connection, drug_names, rxnorm, openfda
        )
        high_priority_count = _seed_high_priority_ddi(connection, rxnorm)
        ddi_corpus_count = _seed_ddi_corpus_sample(
            connection, rxnorm, sample_size=ddi_sample_size
        )

        connection.commit()
        return {
            "dataset_sources": len(DATASET_SOURCES),
            "ingredients": rxnorm_counts["ingredients"],
            "medications": rxnorm_counts["medications"],
            "dosage_rules": rxnorm_counts["dosage_rules"],
            "high_priority_rules": high_priority_count,
            "ddi_corpus_rules": ddi_corpus_count,
        }
    finally:
        if owns_connection:
            connection.close()
