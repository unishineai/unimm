"""Only synthetic, deliberately invalid test samples, assembled in memory."""

import unittest

from unimm import security


def fake_samples():
    dummy = "FAKEonly" * 5
    yield "api-key", "sk-" + dummy
    yield "api-key", "sk-proj-" + dummy
    yield "api-key", "sk_" + "test_" + dummy
    yield "api-key", "AIza" + dummy
    yield "api-key", 'PY_EXAMPLE_API_KEY = "' + dummy + '"'
    yield "private-key", "-----BEGIN " + "PRIVATE KEY-----"
    yield "private-key", "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
    yield "private-key", "-----BEGIN " + "ENCRYPTED PRIVATE KEY-----"
    yield "github-token", "ghp_" + dummy
    yield "github-token", "github_" + "pat_" + dummy
    yield "aws-key", "AKIA" + "FAKE" * 4
    yield "aws-key", "ASIA" + "FAKE" * 4
    yield "jwt", "eyJ" + dummy + ".eyJ" + dummy + "." + dummy
    yield "bearer-token", "Bearer " + dummy
    for protocol in ("postgresql", "mongodb+srv", "mysql+pymysql", "redis"):
        yield "database-url", protocol + "://fake:" + dummy + "@fiction.invalid/example"


class ScanTests(unittest.TestCase):
    def test_rejects_each_family_even_next_to_chinese(self):
        for i, (family, sample) in enumerate(fake_samples()):
            with self.subTest(family=family, i=i):
                value = {"items": [{"content": "前文\n" + sample + "。结束"}]}
                with self.assertRaises(security.SecretError) as caught:
                    security.require_clean(value)
                message = str(caught.exception)
                self.assertIn(family + " at $.items[0].content", message)
                self.assertFalse("FAKE" in message or sample in message)

    def test_dictionary_credentials_cannot_hide_in_nested_fields(self):
        for field in ("apiKey", "password", "client_secret", "access_token",
                      "AWS_SECRET_ACCESS_KEY", "Authorization", "private_key"):
            with self.subTest(field=field):
                hits = security.find_secrets({"source": [{field: "dummy-only"}]})
                self.assertTrue(any(" at $.source[0]." in hit for hit in hits))
                self.assertFalse(any("dummy" in hit for hit in hits))

    def test_dynamic_keys_are_scanned_but_never_echoed(self):
        data = {"ghp_" + "FAKE" * 9: {"untrusted-field": "sk-" + "FAKE" * 8}}
        hits = security.find_secrets(data)
        self.assertEqual(len(hits), 2)
        self.assertTrue(any("github-token" in hit for hit in hits))
        self.assertTrue(any("api-key" in hit for hit in hits))
        self.assertTrue(all("untrusted" not in hit and "FAKE" not in hit for hit in hits))

    def test_non_credentials_pass(self):
        data = {
            "id": "00000000-f00d-4abc-8123-123456789012",
            "created_at": "2026-02-03T04:05:06.123456+00:00",
            "digest": "0123456789abcdef" * 4,
            "notes": ["API key handling", "如何轮换密钥", "risk-management-process",
                      "postgresql://fiction.invalid/dev", 'env.get("API_KEY")',
                      'token = os.getenv("EXAMPLE_TOKEN")', "api_key = None",
                      '"private-key": r"expression"', '"api-key": (',
                      "密码：已脱敏", "access_token = [REDACTED]", "token == value"],
            "examples": [True, None, 0.6, 1],
        }
        self.assertEqual(security.find_secrets(data), [])
        self.assertIsNone(security.require_clean(data))

    def test_assignments_in_notes_are_blocked_before_persistence(self):
        for label in ("API_KEY", "service_token", "密码", "password", "clientSecret"):
            for separator in ("=", ": ", '": "', "："):
                sample = label + separator + "fake_example_only"
                with self.assertRaises(security.SecretError):
                    security.require_clean(sample)

    def test_unsupported_types_are_not_silently_skipped(self):
        for obj in (b"data", {42: "value"}, object(), float("nan")):
            with self.assertRaises((TypeError, ValueError)):
                security.require_clean(obj)


class RedactTests(unittest.TestCase):
    def test_removes_private_fragments_even_when_multiline(self):
        for fragment in ("[private]内部\n片段[/private]", "<private>内部</private>",
                         "[[private:内部]]", "[private]内部"):
            with self.subTest(fragment=fragment):
                self.assertEqual(security.redact("保留" + fragment), "保留[REDACTED]")

    def test_nested_private_fragments_do_not_expose_outer_text(self):
        text = "前文[private]甲[private]乙[/private]丙[/private]后文"
        self.assertEqual(security.redact(text), "前文[REDACTED]后文")

    def test_quoted_path_can_contain_spaces(self):
        path = "Z" + r":\fictional folder\example.md"
        self.assertEqual(security.redact('打开 "' + path + '" 继续'), "打开 [REDACTED] 继续")

    def test_removes_contacts_urls_addresses_and_absolute_paths(self):
        # Reserved documentation ranges and fictional strings only.
        for sample in ("demo" + "@fixture.invalid", "https" + "://fixture.invalid/doc?q=1",
                       "192.0.2.52", "2001:db8::1", "+1 (202) 555-0100",
                       "138" + "0000" * 2, "Z" + r":\fictional\草稿.txt",
                       "Z" + ":/fictional/work.txt", r"\\fictional\share\file",
                       "/fictional/path.txt"):
            with self.subTest(sample=sample):
                self.assertEqual(security.redact("前文 " + sample + "，继续。"),
                                 "前文 [REDACTED]，继续。")

    def test_keeps_chinese_timestamps_ids_and_relative_references(self):
        text = ("项目计划 2026-12-31T03:04:05Z 截止，下次核对。 "
                "00000000-f00d-4abc-8123-123456789012 docs/readme.md")
        self.assertEqual(security.redact(text), text)
