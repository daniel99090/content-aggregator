import socket

import pytest

from readdesk.errors import AppError, FetchError
from readdesk.transport import fetch_feed, public_ip


def test_private_dns_answer_rejected(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.1", 443))])
    with pytest.raises(FetchError):
        public_ip("example.com", 443)


def test_public_and_private_mixed_dns_rejected(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))])
    with pytest.raises(FetchError):
        public_ip("example.com", 443)


def test_pinned_address_preserves_tls_hostname_and_host_header(monkeypatch):
    calls = []
    monkeypatch.setattr("readdesk.transport.public_ip", lambda *_: "8.8.8.8")

    class Response:
        status = 304
        headers = {}
        def close(self):
            pass

    class Pool:
        def __init__(self, host, **kwargs):
            calls.append((host, kwargs))
        def request(self, method, target, **kwargs):
            assert kwargs["headers"]["Host"] == "example.com"
            assert kwargs["redirect"] is False and kwargs["retries"] is False
            return Response()
        def close(self):
            pass

    monkeypatch.setattr("readdesk.transport.urllib3.HTTPSConnectionPool", Pool)
    assert fetch_feed("https://example.com/feed").status == 304
    assert calls[0][0] == "8.8.8.8"
    assert calls[0][1]["server_hostname"] == "example.com"
    assert calls[0][1]["assert_hostname"] == "example.com"


def test_redirect_to_private_destination_rejected(monkeypatch):
    monkeypatch.setattr("readdesk.transport.public_ip", lambda *_: "8.8.8.8")

    class Response:
        status = 302
        headers = {"Location": "https://127.0.0.1/private"}
        def close(self):
            pass

    class Pool:
        def __init__(self, *args, **kwargs):
            pass
        def request(self, *_args, **_kwargs):
            return Response()
        def close(self):
            pass

    monkeypatch.setattr("readdesk.transport.urllib3.HTTPSConnectionPool", Pool)
    with pytest.raises(AppError):
        fetch_feed("https://example.com/feed")
