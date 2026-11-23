from django.db import models
from utils.fields import UniversalListField as ArrayField

class Product(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    category = models.ForeignKey(
        'db.Category', on_delete=models.SET_NULL, null=True, blank=True,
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
        app_label = 'db'
        db_table = 'products'
        managed = False

    def __str__(self):
        return self.name


class ProductVariant(models.Model):
    id = models.BigAutoField(primary_key=True)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, db_column='product_id', related_name='variants'
    )
    sku = models.TextField(null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    mrp = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    stock = models.IntegerField(default=0)
    sort_order = models.IntegerField(default=0)

    class Meta:
        app_label = 'db'
        db_table = 'product_variants'
        managed = False

    def __str__(self):
        return f"Variant #{self.id} for Product #{self.product_id} (Rs {self.price})"


class VariantSize(models.Model):
    id = models.BigAutoField(primary_key=True)
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, db_column='variant_id', related_name='sizes'
    )
    size_name = models.TextField()
    sku = models.TextField(null=True, blank=True)
    stock = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'db'
        db_table = 'variant_sizes'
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
        app_label = 'db'
        db_table = 'variant_images'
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
        app_label = 'db'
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
        app_label = 'db'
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
        app_label = 'db'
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
        app_label = 'db'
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
        app_label = 'db'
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
        app_label = 'db'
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
        app_label = 'db'
        db_table = 'product_filters'
        managed = False


class Variable(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField(unique=True)
    variable_type = models.TextField(default='custom')
    unit_system = models.TextField(null=True, blank=True)
    display_type = models.TextField(default='buttons')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'variables'
        managed = False

    def __str__(self):
        return self.name


class VariableValue(models.Model):
    id = models.BigAutoField(primary_key=True)
    variable = models.ForeignKey(
        Variable, on_delete=models.CASCADE, db_column='variable_id', related_name='values'
    )
    label = models.TextField()
    value = models.TextField(null=True, blank=True)
    color_hex = models.TextField(null=True, blank=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        app_label = 'db'
        db_table = 'variable_values'
        managed = False

    def __str__(self):
        return f"{self.variable.name}: {self.label}"


class VariantValuePivot(models.Model):
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE, db_column='variant_id', primary_key=True
    )
    variable_value = models.ForeignKey(
        VariableValue, on_delete=models.CASCADE, db_column='variable_value_id'
    )

    class Meta:
        app_label = 'db'
        db_table = 'variant_value_pivot'
        unique_together = (('variant', 'variable_value'),)
        managed = False


class Attribute(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField(unique=True)
    slug = models.CharField(max_length=255, unique=True)
    input_type = models.TextField(default='select')
    display_type = models.TextField(default='dropdown')
    allow_custom = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)
    scope = models.CharField(max_length=50, default='product')
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'attributes'
        managed = False

    def __str__(self):
        return self.name


class AttributeValue(models.Model):
    id = models.BigAutoField(primary_key=True)
    attribute = models.ForeignKey(
        Attribute, on_delete=models.CASCADE, db_column='attribute_id', related_name='values'
    )
    label = models.TextField()
    value = models.TextField()
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'attribute_values'
        managed = False

    def __str__(self):
        return f"{self.attribute.name}: {self.label}"
