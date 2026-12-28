import pytest

from src.cli.app_menu import show_doctor_dashboard, show_patient_menu
from src.main import build_app_services

from tests.helpers import (
    PATIENT_PASSWORD,
    FakeRxNorm,
    add_medication,
    identities,
    insert_interaction_rule,
    register_patient,
    switch_to_doctor,
)


@pytest.fixture()
def app(connection):
    services = build_app_services(connection)
    services.medications.resolver.rxnorm = FakeRxNorm(
        identities(
            coumadin=("warfarin", "11289"),
            warfarin=("warfarin", "11289"),
            aspirin=("aspirin", "1191"),
        )
    )
    return services


@pytest.fixture()
def screened_patient(connection, app):
    patient = register_patient(app.patients)
    app.auth.authenticate_patient("ada", PATIENT_PASSWORD)
    for product_name in ("Coumadin", "Warfarin", "Aspirin"):
        add_medication(app.medications, patient.patient_id, product_name)
    insert_interaction_rule(connection)
    return patient


def _answer(monkeypatch, *answers):
    replies = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _label: next(replies))


def test_patient_menu_runs_each_check(app, screened_patient, monkeypatch, capsys):
    _answer(monkeypatch, "4", "7", "9", "10", "11", "8", "1", "12")

    show_patient_menu(app)

    output = capsys.readouterr().out
    assert "INTERACTION MATCHES:" in output
    assert "[INTERACTION MATCH]" in output
    assert "[DUPLICATE INGREDIENT]" in output
    assert "[DOSE CHECK]" in output
    assert "PREVIOUS SAFETY REPORTS" in output
    assert not app.auth.session.is_authenticated


def test_doctor_menu_reviews_alerts_and_opens_imports(
    app, screened_patient, monkeypatch, capsys
):
    report = app.analysis.run_safety_analysis(screened_patient.patient_id)
    alert_id = str(report.alerts[0].alert_id)
    switch_to_doctor(app.auth)
    acknowledge = ("9", alert_id)
    note = ("10", alert_id, "Reviewed.")
    imports = ("15", "6", "13")
    _answer(monkeypatch, *acknowledge, *note, "11", *imports, "99", "16")

    show_doctor_dashboard(app)

    output = capsys.readouterr().out
    assert "acknowledged" in output
    assert "Review note saved" in output
    assert "AUDIT HISTORY" in output
    assert "Import result:" in output
    assert "Invalid option." in output
    assert not app.auth.session.is_authenticated
