import unittest
import uuid

from app.adapters.auth.local_jwt_auth import LocalJWTAuthProvider
from app.core.exceptions import AuthenticationError
from app.ports.auth import AuthenticatedUser


class TestLocalJWTAuthProvider(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = LocalJWTAuthProvider(
            secret_key="test-secret-key-at-least-32-bytes-long",
            access_expire_minutes=15,
            refresh_expire_days=7,
        )
        self.user = AuthenticatedUser(
            user_id=uuid.uuid4(),
            email="tm@espirit.local",
            full_name="Tender Manager",
            roles=["TENDER_MANAGER"],
            is_active=True,
        )

    def test_issue_and_decode_tokens(self) -> None:
        tokens = self.provider.issue_tokens(self.user)
        access_claims = self.provider.decode_access_token(tokens.access_token)
        refresh_claims = self.provider.decode_refresh_token(tokens.refresh_token)

        self.assertEqual(access_claims["sub"], str(self.user.user_id))
        self.assertEqual(access_claims["email"], "tm@espirit.local")
        self.assertEqual(access_claims["roles"], ["TENDER_MANAGER"])
        self.assertEqual(refresh_claims["sub"], str(self.user.user_id))

    def test_token_type_confusion_rejected(self) -> None:
        tokens = self.provider.issue_tokens(self.user)
        with self.assertRaises(AuthenticationError):
            self.provider.decode_access_token(tokens.refresh_token)
        with self.assertRaises(AuthenticationError):
            self.provider.decode_refresh_token(tokens.access_token)

    def test_tampered_token_rejected(self) -> None:
        tokens = self.provider.issue_tokens(self.user)
        bad_token = tokens.access_token[:-4] + "xxxx"
        with self.assertRaises(AuthenticationError):
            self.provider.decode_access_token(bad_token)

    def test_short_secret_rejected(self) -> None:
        with self.assertRaises(ValueError):
            LocalJWTAuthProvider(secret_key="too-short")


if __name__ == "__main__":
    unittest.main()
