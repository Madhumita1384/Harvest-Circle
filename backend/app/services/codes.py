import secrets
import string

_ALPHA = string.ascii_uppercase + string.digits


def short_code(prefix: str, n: int = 8) -> str:
    return prefix + "".join(secrets.choice(_ALPHA) for _ in range(n))


def otp() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def qr_token() -> str:
    return secrets.token_urlsafe(24)
