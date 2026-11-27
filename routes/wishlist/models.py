from django.db import models

class Wishlist(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.IntegerField()
    product = models.ForeignKey(
        'db.Product', on_delete=models.CASCADE, db_column='product_id', related_name='wishlist_items'
    )
    variant = models.ForeignKey(
        'db.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True,
        db_column='variant_id', related_name='wishlist_items'
    )
    color = models.TextField(null=True, blank=True)
    size = models.TextField(null=True, blank=True)
    product_data = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'db'
        db_table = 'wishlist'
        managed = False

    def __str__(self):
        return f"WishlistItem #{self.id} (user={self.user_id}, product={self.product_id}, color={self.color})"
