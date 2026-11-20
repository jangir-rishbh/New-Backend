from django.db import models

class Profile(models.Model):
    id = models.BigAutoField(primary_key=True)
    full_name = models.TextField()
    email = models.TextField(unique=True)
    password_hash = models.TextField()
    phone = models.TextField(null=True, blank=True)
    email_verified = models.BooleanField(default=False)
    status = models.TextField(default='active')
    role = models.TextField(default='customer')
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'db'
        db_table = 'profiles'
        managed = False
        indexes = [
            models.Index(fields=['email'], name='idx_profiles_email'),
            models.Index(fields=['email', 'status'], name='idx_profiles_email_status'),
            models.Index(fields=['status'], name='idx_profiles_status'),
        ]

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def __str__(self):
        return f"{self.email} ({self.role})"


class AdminUser(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(
        Profile, on_delete=models.CASCADE, db_column='user_id', related_name='admin_user'
    )
    is_super_admin = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'db'
        db_table = 'admin_users'
        managed = False

    def __str__(self):
        return f"Admin: {self.user.email} (super={self.is_super_admin})"


class UserDetail(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(
        Profile, on_delete=models.CASCADE, db_column='user_id', related_name='details'
    )
    dob = models.DateField(null=True, blank=True)
    gender = models.TextField(null=True, blank=True)
    profile_image_url = models.TextField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'db'
        db_table = 'user_details'
        managed = False


class RefreshToken(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        Profile, on_delete=models.CASCADE, db_column='user_id', related_name='refresh_tokens'
    )
    token_hash = models.TextField(unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    replaced_by_hash = models.TextField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    ip_address = models.TextField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'refresh_tokens'
        managed = False
        indexes = [
            models.Index(fields=['token_hash'], name='idx_rf_token_hash'),
            models.Index(fields=['user_id', 'revoked_at'], name='idx_rf_user_revoked'),
            models.Index(fields=['expires_at', 'revoked_at'], name='idx_rf_exp_revoked'),
        ]
