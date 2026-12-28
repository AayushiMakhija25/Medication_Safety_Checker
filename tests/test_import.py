import pytest

from src.data.models import IngredientIdentity
from src.database.ingredient_repository import IngredientRepository
from src.exceptions import ExternalSourceError, ImportValidationError
from src.services.auth_service import AuthService
from src.services.import_service import ImportService
from src.services.patient_service import PatientService

from tests.helpers import FakeDDICorpus, FakeRxNorm


@pytest.fixture()
def doctor(connection):
    auth = AuthService(connection)
    auth.ensure_default_doctor("doc1", "docpass1")
    auth.authenticate_doctor("doc1", "docpass1")
    return auth


@pytest.fixture()
def imports(doctor):
    rxnorm = FakeRxNorm(
        {
            "lipitor": [IngredientIdentity(name="atorvastatin", rxcui="83367")],
            "combo-pack": [
                IngredientIdentity(name="ingredient-a", rxcui="1"),
                IngredientIdentity(name="ingredient-b", rxcui="2"),
            ],
        }
    )
    return ImportService(doctor, rxnorm=rxnorm, ddi_corpus=FakeDDICorpus())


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


def _unmapped_medication(product_name, **overrides):
    fields = {
        "product_name": product_name,
        "generic_name": None,
        "ingredient_name": None,
        "rxcui": None,
        "source_record_id": product_name,
    }
    fields.update(overrides)
    return _valid_medication(**fields)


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


def _validated_rule_id(imports):
    imports.import_interaction_subset([_valid_interaction()])
    imports.validate_staged_rules()
    return imports.list_staged_rules()[0].staging_id


def test_uc18_imports_standardized_medication_references(connection, imports):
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


def test_uc19_rejects_medication_records_with_invalid_structure(connection, imports):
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


def test_uc20_marks_ambiguous_mappings_instead_of_guessing(imports):
    counts = imports.import_medication_references([_unmapped_medication("combo-pack")])
    pending = imports.list_unresolved_mappings()[0]

    assert counts.ambiguous == 1
    assert pending.mapping_status == "ambiguous"
    assert pending.candidate_ingredients[0].name == "ingredient-a"


def test_uc20_marks_unknown_products_unresolved(imports):
    counts = imports.import_medication_references(
        [_unmapped_medication("unknown-brand")]
    )

    assert counts.unresolved == 1


def test_known_rxcui_is_mapped_to_its_ingredient(connection, imports):
    ingredient_id = IngredientRepository(connection).ensure("warfarin", "11289")

    counts = imports.import_medication_references(
        [_unmapped_medication("Coumadin", rxcui="11289")]
    )
    catalog = connection.execute("SELECT ingredient_id FROM medications").fetchone()

    assert counts.valid == 1
    assert catalog["ingredient_id"] == ingredient_id


def test_unknown_rxcui_is_left_for_review(imports):
    counts = imports.import_medication_references(
        [_unmapped_medication("Mystery", rxcui="999")]
    )

    assert counts.unresolved == 1


def test_failed_lookup_is_reported_for_review(doctor):
    class OfflineRxNorm:
        def resolve_ingredient_candidates(self, name):
            raise ExternalSourceError("offline")

    imports = ImportService(doctor, rxnorm=OfflineRxNorm(), ddi_corpus=FakeDDICorpus())
    imports.import_medication_references([_unmapped_medication("Mystery")])

    pending = imports.list_unresolved_mappings()[0]
    assert "lookup failed" in pending.validation_message


def test_uc21_approves_or_leaves_unresolved_mappings(connection, imports):
    imports.import_medication_references(
        [_unmapped_medication("unknown-brand"), _unmapped_medication("combo-pack")]
    )
    unknown, combo = imports.list_unresolved_mappings()

    approved = imports.approve_mapping(
        unknown.staging_id, ingredient_name="demo-ingredient", rxcui="99"
    )
    left = imports.leave_mapping_unresolved(combo.staging_id)

    assert approved.mapping_status == "approved"
    assert left.mapping_status == "unresolved"
    catalog = connection.execute(
        "SELECT ingredient_id FROM medications WHERE product_name = 'unknown-brand'"
    ).fetchone()
    assert catalog["ingredient_id"] is not None


def test_invalid_records_cannot_be_reviewed(imports):
    imports.import_medication_references([_valid_medication(product_name="")])

    with pytest.raises(ImportValidationError):
        imports.approve_mapping(1, ingredient_name="aspirin")
    with pytest.raises(ImportValidationError):
        imports.leave_mapping_unresolved(1)


def test_uc22_stages_interaction_subset_before_activation(imports):
    counts = imports.import_ddi_corpus_subset(sample_size=1)
    staged = imports.list_staged_rules()[0]

    assert counts.staged == 1
    assert staged.validation_status == "pending"
    assert staged.review_status == "staged"
    assert imports.list_active_rules() == []


def test_uc23_validates_interaction_rules_before_use(imports):
    imports.import_interaction_subset(
        [
            _valid_interaction(),
            _valid_interaction(relation="NONE", source_record_id="pair-none"),
        ]
    )

    counts = imports.validate_staged_rules()
    statuses = {
        row.source_record_id: row.validation_status
        for row in imports.list_staged_rules()
    }

    assert counts.valid == 1
    assert counts.invalid == 1
    assert statuses["pair-1"] == "valid"
    assert statuses["pair-none"] == "invalid"


def test_uc24_activates_only_reviewed_valid_rules(imports):
    staging_id = _validated_rule_id(imports)

    with pytest.raises(ImportValidationError):
        imports.activate_rule(staging_id)

    imports.review_staged_rule(staging_id)
    activated = imports.activate_rule(staging_id)
    active_rule = imports.list_active_rules()[0]

    assert activated.review_status == "activated"
    assert activated.activated_rule_id == active_rule.rule_id
    assert active_rule.ingredient_a_name == "warfarin"


def test_activated_rule_cannot_be_reviewed_again(imports):
    staging_id = _validated_rule_id(imports)
    imports.review_staged_rule(staging_id)
    imports.activate_rule(staging_id)

    with pytest.raises(ImportValidationError):
        imports.review_staged_rule(staging_id)


def test_import_reuses_the_matching_existing_ingredient(connection, imports):
    ingredients = IngredientRepository(connection)
    expected_id = ingredients.ensure("atorvastatin", "83367")
    ingredients.ensure("amiodarone", "703")

    imports.import_medication_references([_valid_medication()])

    mapping = connection.execute(
        "SELECT ingredient_id FROM medications WHERE product_name = 'Lipitor'"
    ).fetchone()
    assert mapping["ingredient_id"] == expected_id


def test_import_keeps_brands_that_share_an_ingredient(connection, imports):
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
