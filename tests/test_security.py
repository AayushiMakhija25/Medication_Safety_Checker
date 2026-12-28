from src.utils.security import hash_password, verify_password


def test_hash_password_does_not_store_plain_text():
    hashed = hash_password("secret1")

    assert hashed != "secret1"
    assert hashed.startswith("pbkdf2_sha256$")


def test_verify_password_accepts_matching_password():
    hashed = hash_password("secret1")

    assert verify_password("secret1", hashed)


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("secret1")

    assert not verify_password("other", hashed)


def test_verify_password_rejects_malformed_hash():
    assert not verify_password("secret1", "not-a-hash")
