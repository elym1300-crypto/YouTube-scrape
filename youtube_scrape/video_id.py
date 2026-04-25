import re
from urllib.parse import urlparse, parse_qs

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class InvalidVideoError(ValueError):
    pass


def extract_video_id(value: str) -> str:
    """Return the 11-character YouTube video ID from a URL or raw ID."""
    value = value.strip()
    if _ID_RE.match(value):
        return value

    parsed = urlparse(value)
    host = (parsed.hostname or "").lower().lstrip("www.")

    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/", 1)[0]
        if _ID_RE.match(candidate):
            return candidate

    if host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
        qs = parse_qs(parsed.query)
        if "v" in qs and _ID_RE.match(qs["v"][0]):
            return qs["v"][0]
        # /shorts/<id>, /embed/<id>, /live/<id>
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
            if _ID_RE.match(parts[1]):
                return parts[1]

    raise InvalidVideoError(f"Could not parse a YouTube video ID from: {value!r}")
