from django.db import models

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
        app_label = 'db'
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
        app_label = 'db'
        db_table = 'brands'
        managed = False

    def __str__(self):
        return self.name


class CategoryVariable(models.Model):
    id = models.BigAutoField(primary_key=True)
    category = models.ForeignKey(
        'Category', on_delete=models.CASCADE, db_column='category_id', related_name='category_variables'
    )
    variable = models.ForeignKey(
        'Variable', on_delete=models.CASCADE, db_column='variable_id', related_name='category_links'
    )
    is_required = models.BooleanField(default=False)
    sort_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'category_variables'
        unique_together = (('category', 'variable'),)
        managed = False

    def __str__(self):
        return f"Category {self.category_id} -> Variable {self.variable_id}"


class CategoryAttribute(models.Model):
    id = models.BigAutoField(primary_key=True)
    category = models.ForeignKey(
        'Category', on_delete=models.CASCADE, db_column='category_id', related_name='category_attributes'
    )
    attribute = models.ForeignKey(
        'Attribute', on_delete=models.CASCADE, db_column='attribute_id', related_name='category_links'
    )
    is_required = models.BooleanField(default=False)
    sort_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'db'
        db_table = 'category_attributes'
        unique_together = (('category', 'attribute'),)
        managed = False

    def __str__(self):
        return f"Category {self.category_id} -> Attribute {self.attribute_id}"
