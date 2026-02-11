"""Bounded HTTP fetching using urllib3, with public-address pinning per hop."""
import ipaddress
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import urllib3

from .errors import AppError, FetchError
from .urls import feed_url

MAX_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class FetchedFeed:
    body: bytes
    status: int = 200
    etag: str | None = None
    last_modified: str | None = None
    final_url: str = ""


def public_ip(host: str, port: int) -> str:
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise FetchError("Feed hostname could not be resolved.") from exc
    if not addresses:
        raise FetchError("Feed hostname has no usable address.")
    for _family, _kind, _proto, _canonical, sockaddr in addresses:
        address = ipaddress.ip_address(sockaddr[0])
        if not address.is_global or address.is_multicast:
            raise FetchError("Feed host resolves to a private, reserved or loopback address.")
    return addresses[0][4][0]


def _validator(value):
    if value and len(value) <= 512 and not any(ord(char) < 32 or ord(char) == 127 for char in value):
        return value
    return None


def fetch_feed(url: str, etag=None, last_modified=None) -> FetchedFeed:
    current = url
    deadline = time.monotonic() + 45
    headers = {"User-Agent": "ReadDesk/0.1 (self-hosted RSS reader)",
               "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml;q=0.9",
               "Accept-Encoding": "identity"}
    if _validator(etag):
        headers["If-None-Match"] = etag
    if _validator(last_modified):
        headers["If-Modified-Since"] = last_modified
    try:
        for _hop in range(4):
            current = feed_url(current)
            parts = urlsplit(current)
            port = parts.port or (443 if parts.scheme == "https" else 80)
            address = public_ip(parts.hostname, port)
            options = {"timeout": urllib3.Timeout(connect=5, read=5), "maxsize": 1}
            if parts.scheme == "https":
                pool = urllib3.HTTPSConnectionPool(address, port=port, server_hostname=parts.hostname,
                                                   assert_hostname=parts.hostname,
                                                   ssl_context=ssl.create_default_context(), **options)
            else:
                pool = urllib3.HTTPConnectionPool(address, port=port, **options)
            try:
                target = parts.path or "/"
                if parts.query:
                    target += "?" + parts.query
                response = pool.request("GET", target, headers={**headers, "Host": parts.netloc},
                                        preload_content=False, redirect=False, retries=False)
                try:
                    if response.status in {301, 302, 303, 307, 308}:
                        location = response.headers.get("Location")
                        if not location:
                            raise FetchError("Feed redirect did not include a destination.")
                        destination = urljoin(current, location)
                        next_parts = urlsplit(destination)
                        if parts.scheme == "https" and next_parts.scheme != "https":
                            raise FetchError("HTTPS feed redirects may not downgrade to HTTP.")
                        if (parts.scheme, parts.netloc) != (next_parts.scheme, next_parts.netloc):
                            headers.pop("If-None-Match", None)
                            headers.pop("If-Modified-Since", None)
                        current = destination
                        continue
                    if response.status == 304:
                        return FetchedFeed(b"", 304, final_url=current)
                    if response.status != 200:
                        raise FetchError(f"Feed server returned HTTP {response.status}.")
                    if response.headers.get("Content-Encoding", "identity").lower() not in {"identity", ""}:
                        raise FetchError("Feed server ignored the uncompressed response requirement.")
                    length = response.headers.get("Content-Length")
                    if length and (not length.isdigit() or int(length) > MAX_BYTES):
                        raise FetchError("Feed response exceeds the 2 MiB limit or has invalid length.")
                    chunks = []
                    received = 0
                    while True:
                        if time.monotonic() > deadline:
                            raise FetchError("Feed download exceeded its time budget.")
                        chunk = response.read(min(65536, MAX_BYTES + 1 - received), decode_content=False)
                        if not chunk:
                            break
                        chunks.append(chunk)
                        received += len(chunk)
                        if received > MAX_BYTES:
                            raise FetchError("Feed response exceeds the 2 MiB limit.")
                    return FetchedFeed(b"".join(chunks), 200, _validator(response.headers.get("ETag")),
                                       _validator(response.headers.get("Last-Modified")), current)
                finally:
                    response.close()
            finally:
                pool.close()
        raise FetchError("Feed exceeded the redirect limit.")
    except AppError:
        raise
    except (OSError, urllib3.exceptions.HTTPError, ValueError) as exc:
        raise FetchError("Feed connection or TLS validation failed.") from exc
