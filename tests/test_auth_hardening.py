import unittest
import os
import django
import sqlite3
from io import StringIO
from datetime import datetime, timezone, timedelta

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.core.management import call_command
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework import status
from db.models import Profile, RefreshToken
from utils.refresh_token import create_refresh_session, hash_token
from utils.jwt_utils import sign_access_token, verify_access_token

class AuthHardeningTestCase(unittest.TestCase):
    def setUp(self):
        self.client = APIClient()
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_database_indexes_exist(self):
        """Verify that all optimized composite indexes exist in the SQLite database."""
        db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "db.sqlite3")
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        cur.execute("PRAGMA index_list('refresh_tokens')")
        rf_indexes = [r[1] for r in cur.fetchall()]
        self.assertIn("idx_refresh_tokens_token_hash", rf_indexes)
        self.assertIn("idx_refresh_tokens_user_revoked", rf_indexes)
        self.assertIn("idx_refresh_tokens_exp_revoked", rf_indexes)

        cur.execute("PRAGMA index_list('profiles')")
        pf_indexes = [r[1] for r in cur.fetchall()]
        self.assertIn("idx_profiles_email_status", pf_indexes)
        self.assertIn("idx_profiles_status", pf_indexes)
        conn.close()

    def test_cleanup_expired_tokens_command(self):
        """Verify the cleanup_expired_tokens management command in dry-run and live deletion modes."""
        user = Profile.objects.first()
        self.assertIsNotNone(user, "Test requires at least one profile in SQLite")

        now = datetime.now(timezone.utc)
        # 1. Stale token 1: expired 2 days ago
        expired_token = RefreshToken.objects.create(
            user=user,
            token_hash=hash_token("test_expired_cleanup_token_raw_123"),
            expires_at=now - timedelta(days=2),
        )
        # 2. Stale token 2: revoked 10 days ago (cutoff is 7 days)
        revoked_token = RefreshToken.objects.create(
            user=user,
            token_hash=hash_token("test_revoked_cleanup_token_raw_456"),
            expires_at=now + timedelta(days=20),
            revoked_at=now - timedelta(days=10),
        )
        # 3. Active token: valid for 25 more days
        active_token = RefreshToken.objects.create(
            user=user,
            token_hash=hash_token("test_active_token_raw_789"),
            expires_at=now + timedelta(days=25),
        )

        out = StringIO()
        # Test dry-run: should report stale tokens but NOT delete them
        call_command("cleanup_expired_tokens", days=7, dry_run=True, stdout=out)
        output = out.getvalue()
        self.assertIn("[DRY-RUN COMPLETE]", output)
        self.assertTrue(RefreshToken.objects.filter(id=expired_token.id).exists())
        self.assertTrue(RefreshToken.objects.filter(id=revoked_token.id).exists())

        # Test live run: should delete expired and old revoked tokens, but keep active
        out_live = StringIO()
        call_command("cleanup_expired_tokens", days=7, stdout=out_live)
        live_output = out_live.getvalue()
        self.assertIn("Successfully purged", live_output)

        self.assertFalse(RefreshToken.objects.filter(id=expired_token.id).exists())
        self.assertFalse(RefreshToken.objects.filter(id=revoked_token.id).exists())
        self.assertTrue(RefreshToken.objects.filter(id=active_token.id).exists())

        # Clean up active test token
        active_token.delete()

    def test_rate_limiting_on_login(self):
        """Verify that more than 5 requests in 1 minute to /api/auth/login triggers a 429 response."""
        cache.clear()
        client = APIClient()

        # Send 5 rapid requests from IP
        for i in range(5):
            res = client.post("/api/auth/login/", {}, format="json", REMOTE_ADDR="198.51.100.42")
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # 6th request from same IP must be rate-limited
        blocked_res = client.post("/api/auth/login/", {}, format="json", REMOTE_ADDR="198.51.100.42")
        self.assertEqual(blocked_res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(blocked_res.headers.get("Retry-After"), "60")
        body = blocked_res.json()
        self.assertFalse(body.get("success", True))
        self.assertEqual(body.get("code"), "RATE_LIMIT_EXCEEDED")

    def test_rate_limiting_on_check_admin(self):
        """Verify that probing /api/auth/check-admin more than 10 times in 1 minute triggers a 429 response."""
        cache.clear()
        client = APIClient()

        # Send 10 rapid probe requests
        for i in range(10):
            res = client.get("/api/auth/check-admin?userId=999", REMOTE_ADDR="198.51.100.99")
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        # 11th request must be rate-limited
        blocked = client.get("/api/auth/check-admin?userId=999", REMOTE_ADDR="198.51.100.99")
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(blocked.headers.get("Retry-After"), "60")
        body = blocked.json()
        self.assertEqual(body.get("code"), "RATE_LIMIT_EXCEEDED")

    def test_csrf_origin_rejection_on_untrusted_source(self):
        """Verify that state-changing requests to /api/auth/refresh from untrusted origins are blocked with 403."""
        client = APIClient()
        response = client.post(
            "/api/auth/refresh/",
            {},
            format="json",
            HTTP_ORIGIN="https://malicious-phishing-domain.com",
            REMOTE_ADDR="127.0.0.1"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        body = response.json()
        self.assertFalse(body.get("success", True))
        self.assertIn("Cross-site request rejected", body.get("message", ""))

    def test_dual_token_issuance_and_expiry_policy(self):
        """Verify that Access Token expires in 15 minutes and Refresh Token is hashed."""
        user = Profile.objects.first()
        jwt_token = sign_access_token(user)
        verified = verify_access_token(jwt_token)
        self.assertTrue(verified["valid"])
        exp = verified["payload"]["exp"]
        iat = verified["payload"]["iat"]
        self.assertEqual(exp - iat, 900)  # exactly 15 minutes (900 seconds)

        session = create_refresh_session(user.id)
        raw_token = session["raw_token"]
        raw_hash = hash_token(raw_token)
        db_token = RefreshToken.objects.filter(token_hash=raw_hash).first()
        self.assertIsNotNone(db_token)
        self.assertEqual(db_token.user_id, user.id)
        db_token.delete()

if __name__ == "__main__":
    unittest.main()

