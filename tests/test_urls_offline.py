"""Standard-library-only checks, runnable without Flask or installed dependencies."""
import unittest

from readdesk.errors import AppError
from readdesk.urls import canonical_article_url, feed_url, normalize_url


class UrlRulesTest(unittest.TestCase):
    def test_normalizes_host_default_port_and_fragment(self):
        self.assertEqual(normalize_url("HTTPS://Example.COM:443/news#section"), "https://example.com/news")

    def test_keeps_case_sensitive_path(self):
        self.assertEqual(normalize_url("https://example.com/News"), "https://example.com/News")

    def test_canonical_identity_removes_tracking(self):
        self.assertEqual(canonical_article_url("https://example.com/story?utm_source=x&b=2&a=1#top"),
                         "https://example.com/story?a=1&b=2")

    def test_keeps_meaningful_query_parameters(self):
        self.assertNotEqual(canonical_article_url("https://example.com/story?id=1"),
                            canonical_article_url("https://example.com/story?id=2"))

    def test_rejects_non_http_schemes(self):
        for url in ("file:///etc/passwd", "javascript:alert(1)", "ftp://example.com/feed"):
            with self.subTest(url=url), self.assertRaises(AppError):
                normalize_url(url)

    def test_rejects_credentials(self):
        with self.assertRaises(AppError):
            normalize_url("https://user:secret@example.com/feed")

    def test_rejects_unapproved_ports(self):
        with self.assertRaises(AppError):
            normalize_url("https://example.com:8080/feed")

    def test_rejects_whitespace_controls_and_backslashes(self):
        for url in ("https://example.com/a b", "https://example.com/\n", "https://example.com\\@127.0.0.1/"):
            with self.subTest(url=url), self.assertRaises(AppError):
                normalize_url(url)

    def test_rejects_local_names(self):
        for url in ("http://localhost/feed", "http://machine.local/feed", "http://intranet/feed"):
            with self.subTest(url=url), self.assertRaises(AppError):
                feed_url(url)

    def test_rejects_nonpublic_ip_literals(self):
        for url in ("http://127.0.0.1/feed", "http://10.1.1.1/feed", "http://169.254.169.254/feed", "http://[::1]/feed", "http://224.0.0.1/feed"):
            with self.subTest(url=url), self.assertRaises(AppError):
                feed_url(url)

    def test_public_hostname_is_validated_without_dns(self):
        self.assertEqual(feed_url("https://example.com/feed.xml"), "https://example.com/feed.xml")

    def test_rejects_oversize_url(self):
        with self.assertRaises(AppError):
            normalize_url("https://example.com/" + "a" * 2048)


if __name__ == "__main__":
    unittest.main()
