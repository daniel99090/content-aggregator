"""Pure URL rules. DNS/address enforcement lives in the HTTP transport."""
import ipaddress
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from .errors import AppError


def normalize_url(value: str) -> str:
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 33 or ord(c) == 127 for c in value):
        raise AppError("Use an HTTP(S) URL without spaces or control characters, at most 2048 characters.")
    try:
        parts = urlsplit(value)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname or parts.username is not None or parts.password is not None:
            raise ValueError
        if "\\" in value or "%" in parts.hostname:
            raise ValueError
        host = parts.hostname.encode("idna").decode("ascii").lower().rstrip(".")
        port = parts.port
        if port not in {None, 80, 443}:
            raise ValueError
        authority = f"[{host}]" if ":" in host else host
        if port and port != (443 if parts.scheme.lower() == "https" else 80):
            authority += f":{port}"
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="%&=/:?@!$'()*+,;~-._")
        normalized = urlunsplit((parts.scheme.lower(), authority, path, query, ""))
        if len(normalized) > 2048:
            raise ValueError
        return normalized
    except (ValueError, UnicodeError) as exc:
        raise AppError("Use an HTTP(S) URL on port 80 or 443 without embedded credentials.") from exc


def feed_url(value: str) -> str:
    normalized = normalize_url(value)
    host = urlsplit(normalized).hostname
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise AppError("Feed URLs must refer to public internet hosts.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host:
            raise AppError("Feed URLs must use a public fully qualified hostname.")
    else:
        if not address.is_global or address.is_multicast:
            raise AppError("Private, reserved and loopback feed addresses are not allowed.")
    return normalized


def canonical_article_url(value: str) -> str:
    normalized = normalize_url(value)
    parts = urlsplit(normalized)
    query = sorted((key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
                   if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid"})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))
