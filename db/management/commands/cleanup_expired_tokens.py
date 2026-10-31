import sys
from datetime import datetime, timezone, timedelta
from django.core.management.base import BaseCommand
from django.db.models import Q
from db.models import RefreshToken

class Command(BaseCommand):
    help = "Cleans up expired and old revoked refresh tokens from the database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help="Retention period in days for revoked tokens (default: 7 days).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview how many tokens would be deleted without actually modifying the database.",
        )

    def handle(self, *args, **options):
        retention_days = options["days"]
        is_dry_run = options["dry_run"]
        now = datetime.now(timezone.utc)
        revoked_cutoff = now - timedelta(days=retention_days)

        query = Q(expires_at__lt=now) | Q(revoked_at__isnull=False, revoked_at__lt=revoked_cutoff)
        stale_tokens = RefreshToken.objects.filter(query)
        total_stale = stale_tokens.count()

        mode_str = "[DRY-RUN]" if is_dry_run else "[ACTIVE CLEANUP]"
        self.stdout.write(f"{mode_str} Scanning refresh_tokens table...")
        self.stdout.write(f"   - Current Time (UTC): {now.isoformat()}")
        self.stdout.write(f"   - Expired Tokens (expires_at < now): {RefreshToken.objects.filter(expires_at__lt=now).count()}")
        self.stdout.write(f"   - Old Revoked Tokens (revoked > {retention_days}d ago): {RefreshToken.objects.filter(revoked_at__isnull=False, revoked_at__lt=revoked_cutoff).count()}")
        self.stdout.write(f"   - Total Stale Tokens Identified: {total_stale}")

        if is_dry_run:
            self.stdout.write(self.style.WARNING(f"[DRY-RUN COMPLETE] Would delete {total_stale} stale refresh token(s). Database untouched."))
            return

        if total_stale == 0:
            self.stdout.write(self.style.SUCCESS("[SUCCESS] No expired or old revoked tokens to clean up."))
            return

        deleted_count, _ = stale_tokens.delete()
        self.stdout.write(self.style.SUCCESS(f"[SUCCESS] Successfully purged {deleted_count} stale refresh token(s) from database."))

