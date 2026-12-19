import re
import unicodedata


def title_case(text: str) -> str:
    """Capitalise the first letter of every word."""
    return " ".join(w[:1].upper() + w[1:] for w in text.split(" "))


def slugify(text: str, max_length: int = 50) -> str:
    """URL-safe ASCII slug; see the rules in the task."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug[:max_length].rstrip("-")
