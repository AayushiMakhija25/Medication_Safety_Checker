import pytest

from src.data.models import IngredientIdentity
from src.exceptions import ImportValidationError
from src.services.auth_service import AuthService
from src.services.import_service import ImportService
from src.services.patient_service import PatientService

from tests.helpers import FakeDDICorpus, FakeRxNorm


def _doctor_imports(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")
    rxnorm = FakeRxNorm(
        {
            "lipitor": [IngredientIdentity(name="atorvastatin", rxcui="83367")],
            "combo-pack": [
                IngredientIdentity(name="ingredient-a", rxcui="1"),
                IngredientIdentity(name="ingredient-b", rxcui="2"),
            ],
        }
    )
    imports = ImportService(auth, rxnorm=rxnorm, ddi_corpus=FakeDDICorpus())
    return auth, imports


def _valid_medication(**overrides):
    record = {
        "product_name": "Lipitor",
        "generic_name": "atorvastatin",
        "ingredient_name": "atorvastatin",
        "rxcui": "83367",
        "source_name": "RxNorm – NLM",
        "source_record_id": "lipitor-demo",
        "dataset_version": "demo-v1",
    }
    record.update(overrides)
    return record


def _valid_interaction(**overrides):
    record = {
        "ingredient_a_name": "warfarin",
        "ingredient_b_name": "aspirin",
        "relation": "EFFECT",
        "description": "Increased bleeding risk.",
        "source_name": "DDI Corpus – OpenMed/DDI-Corpus-Processed",
        "source_record_id": "pair-1",
        "version": "demo-v1",
    }
    record.update(overrides)
    return record


def test_uc18_imports_standardized_medication_references(connection):
    _auth, imports = _doctor_imports(connection)

    counts = imports.import_medication_references([_valid_medication()])

    staged = connection.execute(
        "SELECT mapping_status FROM medication_import_staging"
    ).fetchone()
    catalog = connection.execute(
        "SELECT product_name FROM medications WHERE product_name = 'Lipitor'"
    ).fetchone()

    assert counts.imported == 1
    assert counts.valid == 1
    assert staged["mapping_status"] == "valid"
    assert catalog["product_name"] == "Lipitor"


def test_uc19_rejects_medication_records_with_invalid_structure(connection):
    _auth, imports = _doctor_imports(connection)

    counts = imports.import_medication_references(
        [_valid_medication(source_name="", rxcui="not-a-number")]
    )

    staged = connection.execute(
        "SELECT mapping_status, validation_message FROM medication_import_staging"
    ).fetchone()
    catalog_count = connection.execute("SELECT COUNT(*) AS total FROM medications").fetchone()

    assert counts.invalid == 1
    assert staged["mapping_status"] == "invalid"
    assert "Missing required fields" in staged["validation_message"]
    assert catalog_count["total"] == 0


def test_uc20_marks_ambiguous_mappings_instead_of_guessing(connection):
    _auth, imports = _doctor_imports(connection)

    counts = imports.import_medication_references(
        [
            _valid_medication(
                product_name="combo-pack",
                generic_name=None,
                ingredient_name=None,
                rxcui=None,
            )
        ]
    )
    unresolved = imports.list_unresolved_mappings()

    assert counts.ambiguous == 1
    assert unresolved[0].mapping_status == "ambiguous"
    assert "ingredient-a" in unresolved[0].candidate_ingredients

    unresolved_counts = imports.import_medication_references(
        [
            _valid_medication(
                product_name="unknown-brand",
                generic_name=None,
                ingredient_name=None,
                rxcui=None,
                source_record_id="unknown-1",
            )
        ]
    )
    assert unresolved_counts.unresolved == 1


def test_uc21_approves_or_leaves_unresolved_mappings(connection):
    _auth, imports = _doctor_imports(connection)
    imports.import_medication_references(
        [
            _valid_medication(
                product_name="unknown-brand",
                generic_name=None,
                ingredient_name=None,
                rxcui=None,
                source_record_id="unknown-1",
            ),
            _valid_medication(
                product_name="combo-pack",
                generic_name=None,
                ingredient_name=None,
                rxcui=None,
                source_record_id="combo-1",
            ),
        ]
    )
    rows = imports.list_unresolved_mappings()
    unknown_id = next(row.staging_id for row in rows if row.product_name == "unknown-brand")
    combo_id = next(row.staging_id for row in rows if row.product_name == "combo-pack")

    approved = imports.approve_mapping(
        unknown_id, ingredient_name="demo-ingredient", rxcui="99"
    )
    left = imports.leave_mapping_unresolved(combo_id)

    assert approved.mapping_status == "approved"
    assert left.mapping_status == "unresolved"
    catalog = connection.execute(
        "SELECT ingredient_id FROM medications WHERE product_name = 'unknown-brand'"
    ).fetchone()
    assert catalog["ingredient_id"] is not None


def test_uc22_stages_interaction_subset_before_activation(connection):
    _auth, imports = _doctor_imports(connection)

    counts = imports.import_ddi_corpus_subset(sample_size=1)
    staged = connection.execute(
        "SELECT validation_status, review_status FROM interaction_import_staging"
    ).fetchone()
    active_count = connection.execute(
        "SELECT COUNT(*) AS total FROM interaction_rules WHERE active = 1"
    ).fetchone()

    assert counts.staged == 1
    assert staged["validation_status"] == "pending"
    assert staged["review_status"] == "staged"
    assert active_count["total"] == 0


def test_uc23_validates_interaction_rules_before_use(connection):
    _auth, imports = _doctor_imports(connection)
    imports.import_interaction_subset(
        [
            _valid_interaction(),
            _valid_interaction(
                relation="NONE",
                source_record_id="pair-none",
            ),
        ]
    )

    counts = imports.validate_staged_rules()
    rows = {
        row["source_record_id"]: row["validation_status"]
        for row in connection.execute(
            "SELECT source_record_id, validation_status FROM interaction_import_staging"
        )
    }

    assert counts.valid == 1
    assert counts.invalid == 1
    assert rows["pair-1"] == "valid"
    assert rows["pair-none"] == "invalid"


def test_uc24_activates_only_reviewed_valid_rules(connection):
    _auth, imports = _doctor_imports(connection)
    imports.import_interaction_subset([_valid_interaction()])
    imports.validate_staged_rules()
    staging_id = connection.execute(
        "SELECT staging_id FROM interaction_import_staging"
    ).fetchone()["staging_id"]

    with pytest.raises(ImportValidationError):
        imports.activate_rule(staging_id)

    imports.review_staged_rule(staging_id)
    activated = imports.activate_rule(staging_id)
    active_rules = imports.list_active_rules()

    assert activated.review_status == "activated"
    assert activated.activated_rule_id == active_rules[0].rule_id
    assert active_rules[0].active == 1


def test_import_reuses_the_matching_existing_ingredient(connection):
    _auth, imports = _doctor_imports(connection)
    connection.execute(
        "INSERT INTO ingredients (name, rxcui) VALUES ('atorvastatin', '83367')"
    )
    connection.execute(
        "INSERT INTO ingredients (name, rxcui) VALUES ('amiodarone', '703')"
    )

    imports.import_medication_references([_valid_medication()])

    mapping = connection.execute(
        """
        SELECT i.name FROM medications m
        JOIN ingredients i ON i.ingredient_id = m.ingredient_id
        WHERE m.product_name = 'Lipitor'
        """
    ).fetchone()
    assert mapping["name"] == "atorvastatin"


def test_import_keeps_brands_that_share_an_ingredient(connection):
    _auth, imports = _doctor_imports(connection)

    imports.import_medication_references(
        [_valid_medication(), _valid_medication(product_name="Atorva")]
    )

    products = [
        row["product_name"]
        for row in connection.execute(
            "SELECT product_name FROM medications ORDER BY medication_id"
        )
    ]
    assert products == ["Lipitor", "Atorva"]


def test_patient_cannot_import_reference_data(connection):
    auth = AuthService(connection)
    patients = PatientService(auth_service=auth)
    patients.register_patient(
        full_name="Pat",
        username="pat1",
        password="secret1",
        date_of_birth="1991-02-02",
    )
    auth.authenticate_patient("pat1", "secret1")
    imports = ImportService(auth, rxnorm=FakeRxNorm(), ddi_corpus=FakeDDICorpus())

    with pytest.raises(PermissionError):
        imports.import_medication_references([_valid_medication()])
