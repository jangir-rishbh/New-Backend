from django.db import models


class ShippingSetting(models.Model):
    id = models.BigAutoField(primary_key=True)
    serviceability_mode = models.TextField(default='delhivery_b2c')
    warehouse_city = models.TextField(default='Jodhpur')
    warehouse_state = models.TextField(default='Rajasthan')
    warehouse_pincode = models.TextField(default='333033')
    delivery_date_mode = models.TextField(default='delhivery_tat')
    delhivery_mot = models.TextField(default='S')
    dispatch_handling_days = models.IntegerField(default=1)
    default_min_days = models.IntegerField(default=7)
    default_max_days = models.IntegerField(default=7)
    dispatch_cutoff_hour = models.IntegerField(default=16)  # 4 PM IST
    skip_sundays = models.BooleanField(default=False)
    base_shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    free_delivery_min_order = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    free_delivery_min_qty = models.IntegerField(default=0)
    cod_enabled = models.BooleanField(default=True)
    cod_max_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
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
