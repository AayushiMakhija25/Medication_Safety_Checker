from src.models.medication import Medication


def test_medication_stores_product_identity():
    medication = Medication(
        medication_id=1,
        product_name="amiodarone hydrochloride 200 MG Oral Tablet",
        generic_name="amiodarone",
        rxcui="834346",
        route="ORAL",
    )

    assert medication.product_name.startswith("amiodarone")
    assert medication.rxcui == "834346"
