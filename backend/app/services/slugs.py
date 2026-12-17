import re
import secrets
import unicodedata


def slugify(name: str, max_length: int = 40) -> str:
    """'Daraz Nepal Pvt. Ltd.' -> 'daraz-nepal-pvt-ltd'. Names with no latin letters
    (for example only Devanagari) give 'company'."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:max_length].strip("-")
    return slug or "company"


def slug_candidates(name: str, attempts: int = 6):
    """The plain slug first, then the same slug with a short random suffix."""
    base = slugify(name)
    yield base
    for _ in range(attempts - 1):
        yield f"{base}-{secrets.token_hex(2)}"
