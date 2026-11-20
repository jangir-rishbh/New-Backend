from django.db import models

class Address(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        'db.Profile', on_delete=models.CASCADE, db_column='user_id', related_name='addresses'
    )
    full_name = models.TextField(null=True, blank=True)
    phone = models.TextField(null=True, blank=True)
    alt_phone = models.TextField(null=True, blank=True)
    pincode = models.TextField()
    state = models.TextField()
    city = models.TextField()
    house_no = models.TextField(null=True, blank=True)
    road_area = models.TextField(null=True, blank=True)
    landmark = models.TextField(null=True, blank=True)
    address_line1 = models.TextField(null=True, blank=True)
    country = models.TextField(default='India')
    address_type = models.TextField(default='home')
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'db'
        db_table = 'addresses'
        managed = False

    def __str__(self):
        return f"{self.full_name} ({self.city}, {self.pincode})"
