import os
import django
import bcrypt

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from db.models import Profile, AdminUser

email = "rishbhlamdiwal@gmail.com"
password = "Rishbh@12345"

hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(10)).decode("utf-8")

# Check if profile already exists
admin_profile = Profile.objects.filter(email=email).first()

if not admin_profile:
    # Update the existing super admin account (id=1 or role='super_admin')
    admin_profile = Profile.objects.filter(role="super_admin").first() or Profile.objects.filter(id=1).first()

if admin_profile:
    admin_profile.full_name = "Rishabh Lamdiwal"
    admin_profile.email = email
    admin_profile.password_hash = hashed
    admin_profile.role = "super_admin"
    admin_profile.status = "active"
    admin_profile.email_verified = True
    admin_profile.save()
    print(f"[SUCCESS] Updated existing Super Admin (ID: {admin_profile.id}) to {email}")
else:
    admin_profile = Profile.objects.create(
        full_name="Rishabh Lamdiwal",
        email=email,
        password_hash=hashed,
        phone="+919876543210",
        role="super_admin",
        status="active",
        email_verified=True,
    )
    print(f"[SUCCESS] Created new Super Admin (ID: {admin_profile.id}) with {email}")

admin_entry, created = AdminUser.objects.update_or_create(
    user_id=admin_profile.id,
    defaults={"is_super_admin": True}
)

print("[VERIFIED] AdminUser record active. is_super_admin =", admin_entry.is_super_admin)
print(f"[READY] Login credentials:\n  Email: {email}\n  Password: {password}")

