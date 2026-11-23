from django.db import models

class Order(models.Model):
    id = models.CharField(max_length=64, primary_key=True)
    user = models.ForeignKey(
        'db.Profile', on_delete=models.CASCADE, db_column='user_id', related_name='orders'
    )
    address = models.ForeignKey(
        'db.Address', on_delete=models.RESTRICT, db_column='address_id', related_name='orders'
    )
    payment_method = models.TextField()
    payment_status = models.TextField(default='Pending')
    order_status = models.TextField(default='Pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    razorpay_order_id = models.TextField(null=True, blank=True, unique=True)
    razorpay_payment_id = models.TextField(null=True, blank=True, unique=True)
    notes = models.JSONField(default=list, blank=True)
    timeline = models.JSONField(default=list, blank=True)
    shipment = models.JSONField(default=dict, blank=True)
    refunds = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'db'
        db_table = 'orders'
        managed = False

    def __str__(self):
        return f"Order #{self.id} ({self.order_status}, Rs {self.total_amount})"


class OrderItem(models.Model):
    id = models.BigAutoField(primary_key=True)
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, db_column='order_id', related_name='items'
    )
    variant = models.ForeignKey(
        'db.ProductVariant', on_delete=models.RESTRICT, db_column='variant_id', related_name='order_items'
    )
    quantity = models.IntegerField(default=1)
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)
    size_name = models.TextField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'order_items'
        managed = False

    def __str__(self):
        return f"OrderItem #{self.id} (order={self.order_id}, qty={self.quantity}, price={self.price_at_purchase})"
