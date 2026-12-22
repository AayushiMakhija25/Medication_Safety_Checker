from src.models.session import Session
from src.models.user import ROLE_DOCTOR, User


def test_unauthenticated_session_has_no_safety_actions():
    session = Session()

    assert session.permitted_actions() == []


def test_doctor_session_can_run_safety_check():
    session = Session()
    session.start(User(user_id=1, username="doc1", role=ROLE_DOCTOR))

    assert session.has_permission("run_safety_check")
