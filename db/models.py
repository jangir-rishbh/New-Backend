from django.db import models
from utils.fields import UniversalListField as ArrayField

class Category(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    slug = models.CharField(max_length=255, unique=True)
    description = models.TextField(null=True, blank=True)
    image_url = models.TextField(null=True, blank=True)
    parent = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        db_column='parent_id', related_name='children'
    )
    sort_order = models.IntegerField(default=0)
    show_on_home = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'categories'
        managed = False

    def __str__(self):
        return self.name


class Brand(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    slug = models.CharField(max_length=255, unique=True)
    logo_url = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'brands'
        managed = False

    def __str__(self):
        return self.name


class Product(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        db_column='category_id', related_name='products'
    )
    is_variable = models.BooleanField(default=False)
    is_new = models.BooleanField(default=True)
    slug = models.TextField(null=True, blank=True)
    brand = models.TextField(null=True, blank=True)
    status = models.TextField(default='active')
    mrp = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    pricing_mode = models.TextField(default='same_price')
    video_url = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'products'
        managed = False

    def __str__(self):
        return self.name


class ProductVariant(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='variants'
    )
    price = models.DecimalField(max_digits=10, decimal_places=2)
    mrp = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    stock = models.IntegerField(default=0)
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = 'product_variants'
        managed = False


class VariantSize(models.Model):
    id = models.BigAutoField(primary_key=True)
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, db_column='variant_id', related_name='sizes'
    )
    size_name = models.TextField()
    stock = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'variant_sizes'
        managed = False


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
        db_table = 'admin_users'
        managed = False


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
        db_table = 'user_details'
        managed = False


class Cart(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.IntegerField()
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.SET_NULL, null=True, blank=True, db_column='variant_id', related_name='cart_items'
    )
    quantity = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'cart'
        managed = False


class Wishlist(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.IntegerField()
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='wishlist_items'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'wishlist'
        managed = False


class Address(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        Profile, on_delete=models.CASCADE, db_column='user_id', related_name='addresses'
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
        db_table = 'addresses'
        managed = False


class Order(models.Model):
    id = models.CharField(max_length=64, primary_key=True)
    user = models.ForeignKey(
        Profile, on_delete=models.CASCADE, db_column='user_id', related_name='orders'
    )
    address = models.ForeignKey(
        Address, on_delete=models.RESTRICT, db_column='address_id', related_name='orders'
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
        db_table = 'orders'
        managed = False


class OrderItem(models.Model):
    id = models.BigAutoField(primary_key=True)
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, db_column='order_id', related_name='items'
    )
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.RESTRICT, db_column='variant_id', related_name='order_items'
    )
    quantity = models.IntegerField(default=1)
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'order_items'
        managed = False


class Variable(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField(unique=True)

    class Meta:
        db_table = 'variables'
        managed = False


class VariableValue(models.Model):
    id = models.BigAutoField(primary_key=True)
    variable = models.ForeignKey(
        Variable, on_delete=models.CASCADE, db_column='variable_id', related_name='values'
    )
    label = models.TextField()
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = 'variable_values'
        managed = False


class VariantImage(models.Model):
    id = models.BigAutoField(primary_key=True)
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, db_column='variant_id', related_name='images'
    )
    image_url = models.TextField()
    sort_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'variant_images'
        managed = False


class VariantValuePivot(models.Model):
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, db_column='variant_id', primary_key=True
    )
    variable_value = models.ForeignKey(
        VariableValue, on_delete=models.CASCADE, db_column='variable_value_id'
    )

    class Meta:
        db_table = 'variant_value_pivot'
        unique_together = (('variant', 'variable_value'),)
        managed = False


class ProductDescription(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='description_meta'
    )
    short_description = models.TextField(null=True, blank=True)
    highlights = ArrayField(models.TextField(), default=list, blank=True)
    full_description = models.TextField(null=True, blank=True)
    wash_care = ArrayField(models.TextField(), default=list, blank=True)
    package_contents = ArrayField(models.TextField(), default=list, blank=True)
    specifications = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_descriptions'
        managed = False


class ProductInventory(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='inventory'
    )
    sku = models.TextField(null=True, blank=True)
    manage_stock = models.BooleanField(default=True)
    stock_quantity = models.IntegerField(default=0)
    low_stock_threshold = models.IntegerField(default=5)
    stock_status = models.TextField(default='in_stock')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'product_inventory'
        managed = False


class ProductPolicy(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='policy'
    )
    return_policy = models.TextField(default='7 Days Return & Exchange')
    warranty_period = models.TextField(default='No Warranty')
    service_badges = ArrayField(models.TextField(), default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_policies'
        managed = False


class ProductShipping(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='shipping'
    )
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    length = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    width = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    height = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    shipping_class = models.TextField(default='standard')
    package_type = models.TextField(default='box')
    fragile = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_shipping'
        managed = False


class ProductTax(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='tax'
    )
    tax_class = models.TextField(default='standard')
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.00)
    hsn_code = models.TextField(null=True, blank=True)
    tax_included = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_tax'
        managed = False


class ProductSeo(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='seo'
    )
    meta_title = models.TextField(null=True, blank=True)
    meta_description = models.TextField(null=True, blank=True)
    canonical_url = models.TextField(null=True, blank=True)
    keywords = ArrayField(models.TextField(), default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_seo'
        managed = False


class ProductFilter(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.OneToOneField(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='filter_meta'
    )
    tags = ArrayField(models.TextField(), default=list, blank=True)
    fabric = models.TextField(null=True, blank=True)
    pattern = models.TextField(null=True, blank=True)
    sleeve = models.TextField(null=True, blank=True)
    neck = models.TextField(null=True, blank=True)
    fit = models.TextField(null=True, blank=True)
    occasion = models.TextField(null=True, blank=True)
    season = models.TextField(null=True, blank=True)
    color_family = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'product_filters'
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
        db_table = 'refresh_tokens'
        managed = False
        indexes = [
            models.Index(fields=['token_hash'], name='idx_rf_token_hash'),
            models.Index(fields=['user_id', 'revoked_at'], name='idx_rf_user_revoked'),
            models.Index(fields=['expires_at', 'revoked_at'], name='idx_rf_exp_revoked'),
        ]
