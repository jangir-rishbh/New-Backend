import unittest
import time
from unittest.mock import MagicMock
import bcrypt
from utils.jwt_utils import (
    sign_access_token,
    verify_access_token,
    extract_bearer_token,
    sign_password_reset_token,
    verify_password_reset_token,
    consume_password_reset_token,
)
from utils.refresh_token import (
    generate_raw_token,
    hash_token,
)
from utils.otp_utils import (
    mask_email,
    generate_otp,
    store_otp,
    verify_otp,
)
from utils.slugify_utils import slugify

class AuthUnitTests(unittest.TestCase):
    def test_bcrypt_password_hashing_and_verification(self):
        password = "SecurePassword123!"
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(10)).decode("utf-8")
        self.assertTrue(hashed.startswith("$2b$") or hashed.startswith("$2a$"))
        self.assertTrue(bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8")))
        self.assertFalse(bcrypt.checkpw(b"WrongPassword", hashed.encode("utf-8")))

    def test_jwt_access_token_lifecycle(self):
        mock_user = MagicMock()
        mock_user.id = 42
        mock_user.email = "customer@example.com"
        mock_user.role = "customer"
        mock_user.is_admin = False
        mock_user.is_admin_flag = False

        token = sign_access_token(mock_user)
        self.assertIsInstance(token, str)
        self.assertTrue(len(token) > 20)

        # Verify
        res = verify_access_token(token)
        self.assertTrue(res["valid"])
        self.assertFalse(res["expired"])
        self.assertEqual(res["payload"]["userId"], 42)
        self.assertEqual(res["payload"]["email"], "customer@example.com")
        self.assertEqual(res["payload"]["role"], "customer")
        self.assertFalse(res["payload"]["isAdmin"])

    def test_extract_bearer_token(self):
        token = "abc.123.xyz"
        self.assertEqual(extract_bearer_token(f"Bearer {token}"), token)
        self.assertEqual(extract_bearer_token(f"bearer {token}"), token)
        self.assertIsNone(extract_bearer_token("Basic 12345"))
        self.assertIsNone(extract_bearer_token(""))
        self.assertIsNone(extract_bearer_token(None))

    def test_password_reset_token_issuance_and_consumption(self):
        mock_user = MagicMock()
        mock_user.id = 99
        mock_user.email = "reset@example.com"

        token = sign_password_reset_token(mock_user)
        self.assertIsInstance(token, str)

        # First verification should succeed
        res = verify_password_reset_token(token)
        self.assertTrue(res["valid"])
        self.assertEqual(res["payload"]["userId"], 99)

        # Consume token
        consumed = consume_password_reset_token(token)
        self.assertTrue(consumed)

        # Second verification should be rejected (replay attack prevention)
        res_replay = verify_password_reset_token(token)
        self.assertFalse(res_replay["valid"])
        self.assertEqual(res_replay["reason"], "TOKEN_REUSED")

    def test_refresh_token_generation_and_hashing(self):
        raw_1 = generate_raw_token()
        raw_2 = generate_raw_token()
        self.assertNotEqual(raw_1, raw_2)
        self.assertTrue(len(raw_1) >= 48)

        hash_1 = hash_token(raw_1)
        self.assertEqual(len(hash_1), 64)  # SHA-256 is 64 hex characters
        self.assertEqual(hash_1, hash_token(raw_1))  # Deterministic hash

    def test_email_masking(self):
        self.assertEqual(mask_email("john.doe@gmail.com"), "jo****e@gmail.com")
        self.assertEqual(mask_email("ab@domain.com"), "a***@domain.com")
        self.assertEqual(mask_email(""), "***")

    def test_otp_generation(self):
        otp = generate_otp()
        self.assertEqual(len(otp), 6)
        self.assertTrue(otp.isdigit())

    def test_slug_generation(self):
        slug = slugify("Men's Formal Cotton Shirt")
        self.assertEqual(slug, "mens-formal-cotton-shirt")

if __name__ == "__main__":
    unittest.main()
