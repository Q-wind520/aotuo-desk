import keyring

SERVICE = "exam-console"
ACCOUNT = "api_key"


def set_api_key(key: str) -> None:
    keyring.set_password(SERVICE, ACCOUNT, key)


def get_api_key() -> str:
    return keyring.get_password(SERVICE, ACCOUNT) or ""
