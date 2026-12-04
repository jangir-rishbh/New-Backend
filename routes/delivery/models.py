from django.db import models


class ShippingSetting(models.Model):
    id = models.BigAutoField(primary_key=True)
    serviceability_mode = models.TextField(default='pan_india')  # 'whitelist' | 'pan_india'
    warehouse_city = models.TextField(default='Jodhpur')
    warehouse_state = models.TextField(default='Rajasthan')
    warehouse_pincode = models.TextField(default='342001')
    default_min_days = models.IntegerField(default=3)
    default_max_days = models.IntegerField(default=5)
    dispatch_cutoff_hour = models.IntegerField(default=16)  # 4 PM IST
    skip_sundays = models.BooleanField(default=False)
    base_shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=50.00)
    free_delivery_min_order = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    free_delivery_min_qty = models.IntegerField(default=2)
    cod_enabled = models.BooleanField(default=True)
    cod_max_amount = models.DecimalField(max_digits=10, decimal_places=2, default=10000.00)
    cod_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    respect_product_free_shipping = models.BooleanField(default=False)
    unserviceable_message = models.TextField(
        default='Sorry, we do not currently deliver to this location.'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'db'
        db_table = 'shipping_settings'
        managed = False


class DeliveryZone(models.Model):
    id = models.BigAutoField(primary_key=True)
    zone_name = models.TextField()
    match_type = models.TextField(default='city_state')  # pincode_exact | pincode_prefix | city_state | state
    state = models.TextField(null=True, blank=True)
    city = models.TextField(null=True, blank=True)
    pincodes = models.TextField(null=True, blank=True)  # comma-separated 6-digit pincodes or prefixes
    is_serviceable = models.BooleanField(default=True)
    min_days = models.IntegerField(default=2)
    max_days = models.IntegerField(default=4)
    shipping_fee_override = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    free_delivery_above = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    free_delivery_min_qty = models.IntegerField(null=True, blank=True)
    cod_available = models.BooleanField(default=True)
    express_available = models.BooleanField(default=True)
    priority = models.IntegerField(default=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'db'
        db_table = 'delivery_zones'
        managed = False
