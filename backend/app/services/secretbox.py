"""Encrypts channel access tokens and signing secrets before they are stored (Fernet, from SECRET_KEY).

Without SECRET_KEY the app still runs, but nothing that needs to store a secret can be set up:
connecting a channel or creating a partner connection answers 503 with how to create the key.
Changing SECRET_KEY makes every stored token unreadable: connections then show "Needs attention".
"""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class SecretsNotConfigured(RuntimeError):
    pass


class SecretUnreadable(ValueError):
    """The stored value was encrypted with a different key, or was damaged."""


HOW_TO = 'Create one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" and put it in SECRET_KEY.'


def _fernet() -> Fernet:
    if not settings.secret_key:
        raise SecretsNotConfigured("SECRET_KEY is not set. " + HOW_TO)
    try:
        return Fernet(settings.secret_key.encode())
    except (ValueError, TypeError):
        raise SecretsNotConfigured("SECRET_KEY is not a valid Fernet key. " + HOW_TO)


def configured() -> bool:
    try:
        _fernet()
        return True
    except SecretsNotConfigured:
        return False


def seal(text: str) -> str:
    return _fernet().encrypt(text.encode("utf-8")).decode("ascii")


def unseal(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        raise SecretUnreadable("stored secret cannot be decrypted with the current SECRET_KEY")
