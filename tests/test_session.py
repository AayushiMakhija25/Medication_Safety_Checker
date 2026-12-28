from src.models.session import Session
from src.models.user import ROLE_DOCTOR, ROLE_PATIENT, User


def test_unauthenticated_session_has_no_safety_actions():
    session = Session()

    assert session.permitted_actions() == []


def test_doctor_session_can_run_safety_check():
    session = Session()
    session.start(User(user_id=1, username="doc1", role=ROLE_DOCTOR))

    assert session.has_permission("run_safety_check")
    assert session.has_permission("review_alerts")
    assert session.has_permission("view_audit_history")


def test_patient_session_can_view_own_reports():
    session = Session()
    session.start(User(user_id=2, username="ada", role=ROLE_PATIENT, patient_id=1))

    assert session.has_permission("view_own_reports")
    assert not session.has_permission("review_alerts")
    assert not session.has_permission("view_audit_history")
