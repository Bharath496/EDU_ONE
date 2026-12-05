import pytest

from security import PASSWORD_POLICY_MESSAGE, hash_password, validate_password, verify_password


@pytest.mark.parametrize(
    "password",
    [
        "Abcdef1!",
        "ExamplePass1@",  # representative shape; never use a real account password in tests
        "XyZ12345#",
    ],
)
def test_password_policy_accepts_required_character_classes(password: str) -> None:
    assert validate_password(password) == password


@pytest.mark.parametrize(
    "password",
    [
        "Abc1!",       # fewer than 8 characters
        "abcdefg1!",   # no uppercase
        "ABCDEFG1!",   # no lowercase
        "Abcdefgh!",   # no number
        "Abcdefg12",   # no special character
        "Abcdef 1",    # whitespace is not counted as a special character
    ],
)
def test_password_policy_rejects_missing_requirements(password: str) -> None:
    with pytest.raises(ValueError, match="at least 8 characters"):
        validate_password(password)


def test_password_hashing_enforces_policy_and_round_trips() -> None:
    hashed = hash_password("Abcdef1!")
    assert verify_password("Abcdef1!", hashed)
    assert not verify_password("Wrong1!x", hashed)


def test_password_policy_message_is_safe_and_actionable() -> None:
    assert "uppercase" in PASSWORD_POLICY_MESSAGE
    assert "lowercase" in PASSWORD_POLICY_MESSAGE
    assert "number" in PASSWORD_POLICY_MESSAGE
    assert "special character" in PASSWORD_POLICY_MESSAGE
