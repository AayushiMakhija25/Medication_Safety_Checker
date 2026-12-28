"""Shared test doubles and setup helpers."""

from __future__ import annotations

import requests

from src.data.models import CorpusInteraction, IngredientIdentity, LabelSummary
from src.services.medication_service import MedicationService

PATIENT_PASSWORD = "secret1"
DOCTOR_USERNAME = "doc1"
DOCTOR_PASSWORD = "docpass1"


class FakeRxNorm:
    def __init__(
        self, candidates: dict[str, list[IngredientIdentity]] | None = None
    ):
        self.candidates = {
            name.lower(): values for name, values in (candidates or {}).items()
        }

    def resolve_ingredient_candidates(self, name: str) -> list[IngredientIdentity]:
        return list(self.candidates.get(name.lower(), []))

    def resolve_ingredient(self, name: str) -> IngredientIdentity:
        matches = self.resolve_ingredient_candidates(name)
        if len(matches) == 1:
            return matches[0]
        return IngredientIdentity(name=name, rxcui=None)

    def search_drugs(self, name: str, limit: int = 3) -> list:
        return []


class FakeDDICorpus:
    def fetch_interaction_rows(self, **_kwargs) -> list[CorpusInteraction]:
        return [
            CorpusInteraction(
                sentence="Warfarin interacts with aspirin.",
                drug1="warfarin",
                drug2="aspirin",
                relation="EFFECT",
                source_file="demo.xml",
                sentence_id="s1",
                pair_id="pair-1",
            )
        ]


class FakeOpenFDA:
    def lookup_label(self, drug_name: str) -> LabelSummary | None:
        return None


class FakeResponse:
    def __init__(self, payload, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payload=None, status_code: int = 200, routes=None):
        self.payload = payload
        self.status_code = status_code
        self.routes = routes or {}
        self.headers = {}

    def get(self, url, params=None, timeout=None) -> FakeResponse:
        for suffix, payload in self.routes.items():
            if url.endswith(suffix):
                return FakeResponse(payload, self.status_code)
        return FakeResponse(self.payload, self.status_code)


def identities(**pairs: tuple[str, str]) -> dict[str, list[IngredientIdentity]]:
    return {
        product: [IngredientIdentity(name=name, rxcui=rxcui)]
        for product, (name, rxcui) in pairs.items()
    }


def medication_service(auth, patients, **pairs: tuple[str, str]) -> MedicationService:
    return MedicationService(auth, patients, rxnorm=FakeRxNorm(identities(**pairs)))


def register_patient(patients, username="ada", **overrides):
    payload = {
        "full_name": "Ada Patient",
        "username": username,
        "password": PATIENT_PASSWORD,
        "date_of_birth": "1990-01-01",
        "sex": "female",
    }
    payload.update(overrides)
    registered, _user = patients.register_patient(**payload)
    return registered


def switch_to_doctor(auth):
    auth.logout()
    auth.ensure_default_doctor(DOCTOR_USERNAME, DOCTOR_PASSWORD)
    auth.authenticate_doctor(DOCTOR_USERNAME, DOCTOR_PASSWORD)


def add_medication(medications, patient_id, product_name="Lipitor", **overrides):
    payload = {
        "patient_id": patient_id,
        "product_name": product_name,
        "dose_value": "10",
        "dose_unit": "mg",
        "frequency": "once daily",
        "route": "oral",
        "start_date": "2026-01-01",
        "prescriber": "Dr. Shah",
    }
    payload.update(overrides)
    return medications.add_medication(**payload)


def ingredient_id(connection, name: str) -> int:
    row = connection.execute(
        "SELECT ingredient_id FROM ingredients WHERE lower(name) = lower(?)",
        (name,),
    ).fetchone()
    return row["ingredient_id"]


def count_rows(connection, table: str) -> int:
    return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def insert_interaction_rule(
    connection,
    *,
    ingredient_a: str = "warfarin",
    ingredient_b: str = "aspirin",
    active: int = 1,
    source_record_id: str = "pair-1",
    severity: str | None = None,
    description: str = "Increased bleeding risk.",
):
    with connection:
        connection.execute(
            """
            INSERT INTO interaction_rules (
                ingredient_a_id, ingredient_b_id, relation, description,
                severity_if_sourced, source_name, source_url, source_record_id,
                version, review_status, active
            ) VALUES (?, ?, 'EFFECT', ?, ?, 'DDI Corpus', 'https://example.test/ddi',
                      ?, 'demo-v1', 'activated', ?)
            """,
            (
                ingredient_id(connection, ingredient_a),
                ingredient_id(connection, ingredient_b),
                description,
                severity,
                source_record_id,
                active,
            ),
        )


def insert_dosage_rule(connection, **overrides):
    payload = {
        "formulation": "tablet",
        "route": "oral",
        "population_scope": "adult",
        "min_value": 10.0,
        "max_value": 80.0,
        "unit": "mg",
        "source_url": "https://example.test/atorvastatin-dose",
        "reviewed_by": "prototype demonstration rule",
        "review_date": "2026-01-01",
        "active": 1,
    }
    payload.update(overrides)
    payload.setdefault("ingredient_id", ingredient_id(connection, "atorvastatin"))
    columns = ", ".join(payload)
    placeholders = ", ".join(f":{column}" for column in payload)
    with connection:
        connection.execute(
            f"INSERT INTO dosage_rules ({columns}) VALUES ({placeholders})", payload
        )
