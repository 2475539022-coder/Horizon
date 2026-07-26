"""URL normalization shared by deduplication and intelligence ingestion."""

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


TRACKING_QUERY_PARAMETERS = {
    "_ga",
    "dclid",
    "fbclid",
    "gclid",
    "igshid",
    "li_fat_id",
    "mc_cid",
    "mc_eid",
    "msclkid",
    "ttclid",
    "twclid",
    "vero_id",
}


def normalize_url_for_identity(url: str) -> str:
    """Return a conservative normalized URL string for exact identity checks."""
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    if (scheme, port) in {("http", 80), ("https", 443)}:
        port = None

    netloc = host
    if port is not None:
        netloc = f"{netloc}:{port}"

    path = parsed.path.rstrip("/") or "/"
    query = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered.startswith("utm_") or lowered in TRACKING_QUERY_PARAMETERS:
            continue
        query.append((key, value))

    return urlunsplit((scheme, netloc, path, urlencode(query, doseq=True), ""))
