from django.db import models

class Cart(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.IntegerField()
    variant = models.ForeignKey(
        'db.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True,
        db_column='variant_id', related_name='cart_items'
    )
    quantity = models.IntegerField(default=1)
    size = models.TextField(null=True, blank=True)
    color = models.TextField(null=True, blank=True)
    product_data = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'db'
        db_table = 'cart'
        managed = False

    def __str__(self):
        return f"CartItem #{self.id} (user={self.user_id}, variant={self.variant_id}, size={self.size}, color={self.color}, qty={self.quantity})"
