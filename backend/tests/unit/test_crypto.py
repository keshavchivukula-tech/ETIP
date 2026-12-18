import unittest

from cryptography.fernet import Fernet

from app.core.crypto import SecretCipher, mask_secret


class TestSecretCipher(unittest.TestCase):
    def test_encrypt_decrypt_with_fernet_key(self) -> None:
        key = Fernet.generate_key().decode("utf-8")
        cipher = SecretCipher(key)
        secret = "sk-live-espirit-998877"
        token = cipher.encrypt(secret)
        self.assertNotEqual(token, secret)
        self.assertEqual(cipher.decrypt(token), secret)

    def test_encrypt_decrypt_with_passphrase(self) -> None:
        cipher = SecretCipher("espirit-dev-passphrase-for-testing")
        token = cipher.encrypt("anthropic-key-xyz")
        self.assertEqual(cipher.decrypt(token), "anthropic-key-xyz")

    def test_wrong_key_raises_value_error(self) -> None:
        c1 = SecretCipher(Fernet.generate_key().decode("utf-8"))
        c2 = SecretCipher(Fernet.generate_key().decode("utf-8"))
        token = c1.encrypt("my-api-secret")
        with self.assertRaises(ValueError):
            c2.decrypt(token)

    def test_empty_key_rejected(self) -> None:
        with self.assertRaises(ValueError):
            SecretCipher("")

    def test_mask_secret(self) -> None:
        self.assertEqual(mask_secret(""), "")
        self.assertEqual(mask_secret("abc"), "***")
        self.assertEqual(mask_secret("sk-proj-12345678"), "****5678")


if __name__ == "__main__":
    unittest.main()
