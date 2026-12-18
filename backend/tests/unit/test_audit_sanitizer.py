import unittest

from app.modules.audit.sanitizer import sanitize_audit_payload


class TestAuditSanitizer(unittest.TestCase):
    def test_redacts_nested_secrets_preserving_safe_fields(self) -> None:
        payload = {
            "email": "admin@espirit.local",
            "password": "SuperSecretPassword123!",
            "nested": {
                "api_key": "sk-12345",
                "provider_type": "OPENAI",
                "tokens": [{"access_token": "jwt.abc.def"}, {"model": "gpt-4o"}],
            },
        }
        cleaned = sanitize_audit_payload(payload)
        self.assertEqual(cleaned["email"], "admin@espirit.local")
        self.assertEqual(cleaned["password"], "***REDACTED***")
        self.assertEqual(cleaned["nested"]["api_key"], "***REDACTED***")
        self.assertEqual(cleaned["nested"]["provider_type"], "OPENAI")
        self.assertEqual(cleaned["nested"]["tokens"][0]["access_token"], "***REDACTED***")
        self.assertEqual(cleaned["nested"]["tokens"][1]["model"], "gpt-4o")

    def test_handles_none(self) -> None:
        self.assertIsNone(sanitize_audit_payload(None))


if __name__ == "__main__":
    unittest.main()
