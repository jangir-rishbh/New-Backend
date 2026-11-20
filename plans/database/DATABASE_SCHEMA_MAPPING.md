# Ma Baba Cloth Store — Database Schema Mapping

**Database Target**: Live Supabase PostgreSQL (Public Schema)  
**ORM Strategy**: Django ORM using `Meta.db_table` with `managed = False` (or identical schema constraints) to strictly guarantee that no tables are renamed, dropped, altered, or duplicated.

---

## 1. Table-by-Table Field Mapping (25 Tables)

### 1. `categories` (`public.categories`)
- `id`: `models.BigAutoField(primary_key=True)` (serial in DB)
- `name`: `models.TextField()`
- `slug`: `models.CharField(max_length=255, unique=True)`
- `description`: `models.TextField(null=True, blank=True)`
- `image_url`: `models.TextField(null=True, blank=True)`
- `parent_id`: `models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, db_column='parent_id')`
- `sort_order`: `models.IntegerField(default=0)`
- `show_on_home`: `models.BooleanField(default=False)`
- `is_active`: `models.BooleanField(default=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'categories'`, `managed = False`

### 2. `brands` (`public.brands`)
- `id`: `models.BigAutoField(primary_key=True)`
- `name`: `models.TextField()`
- `slug`: `models.CharField(max_length=255, unique=True)`
- `logo_url`: `models.TextField(null=True, blank=True)`
- `is_active`: `models.BooleanField(default=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'brands'`, `managed = False`

### 3. `products` (`public.products`)
- `id`: `models.BigAutoField(primary_key=True)`
- `name`: `models.TextField()`
- `description`: `models.TextField(null=True, blank=True)`
- `category_id`: `models.ForeignKey('Category', on_delete=models.SET_NULL, null=True, blank=True, db_column='category_id')`
- `is_variable`: `models.BooleanField(default=False)`
- `rating_cache`: `models.DecimalField(max_digits=3, decimal_places=2, default=0.00)`
- `is_new`: `models.BooleanField(default=True)`
- `slug`: `models.TextField(null=True, blank=True)`
- `brand`: `models.TextField(null=True, blank=True)`
- `status`: `models.TextField(default='active')`
- `mrp`: `models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)`
- `selling_price`: `models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)`
- `cost_price`: `models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)`
- `pricing_mode`: `models.TextField(default='same_price')`
- `video_url`: `models.TextField(null=True, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'products'`, `managed = False`

### 4. `product_variants` (`public.product_variants`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.ForeignKey('Product', on_delete=models.CASCADE, db_column='product_id', related_name='variants')`
- `price`: `models.DecimalField(max_digits=10, decimal_places=2)`
- `mrp`: `models.DecimalField(max_digits=10, decimal_places=2, default=0.00)`
- `stock`: `models.IntegerField(default=0)`
- `sort_order`: `models.IntegerField(default=0)`
- **Meta**: `db_table = 'product_variants'`, `managed = False`

### 5. `variant_sizes` (`public.variant_sizes`)
- `id`: `models.BigAutoField(primary_key=True)`
- `variant`: `models.ForeignKey('ProductVariant', on_delete=models.CASCADE, db_column='variant_id', related_name='sizes')`
- `size_name`: `models.TextField()`
- `stock`: `models.IntegerField(default=0)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'variant_sizes'`, `managed = False`

### 6. `profiles` (`public.profiles`)
- `id`: `models.BigAutoField(primary_key=True)`
- `full_name`: `models.TextField()`
- `email`: `models.TextField(unique=True)`
- `password_hash`: `models.TextField()`
- `phone`: `models.TextField(null=True, blank=True)`
- `email_verified`: `models.BooleanField(default=False)`
- `status`: `models.TextField(default='active')`
- `role`: `models.TextField(default='customer')`
- `last_login_at`: `models.DateTimeField(null=True, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'profiles'`, `managed = False`

### 7. `admin_users` (`public.admin_users`)
- `id`: `models.BigAutoField(primary_key=True)`
- `user`: `models.OneToOneField('Profile', on_delete=models.CASCADE, db_column='user_id', related_name='admin_user')`
- `is_super_admin`: `models.BooleanField(default=False)`
- `role`: `models.TextField(default='admin')`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'admin_users'`, `managed = False`

### 8. `user_details` (`public.user_details`)
- `id`: `models.BigAutoField(primary_key=True)`
- `user`: `models.OneToOneField('Profile', on_delete=models.CASCADE, db_column='user_id', related_name='details')`
- `dob`: `models.DateField(null=True, blank=True)`
- `gender`: `models.TextField(null=True, blank=True)`
- `profile_image_url`: `models.TextField(null=True, blank=True)`
- `updated_at`: `models.DateTimeField(auto_now=True)`
- **Meta**: `db_table = 'user_details'`, `managed = False`

### 9. `cart` (`public.cart`)
- `id`: `models.BigAutoField(primary_key=True)`
- `user_id`: `models.IntegerField()` (or UUID if legacy, handled seamlessly in serializers)
- `variant`: `models.ForeignKey('ProductVariant', on_delete=models.SET_NULL, null=True, db_column='variant_id')`
- `quantity`: `models.IntegerField(default=1)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'cart'`, `managed = False`

### 10. `wishlist` (`public.wishlist`)
- `id`: `models.BigAutoField(primary_key=True)`
- `user_id`: `models.IntegerField()`
- `product`: `models.ForeignKey('Product', on_delete=models.CASCADE, db_column='product_id')`
- `product_data`: `models.JSONField(null=True, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'wishlist'`, `managed = False`

### 11. `orders` (`public.orders`)
- `id`: `models.CharField(max_length=64, primary_key=True)` (bigint formatted as string in existing Drizzle schema)
- `user`: `models.ForeignKey('Profile', on_delete=models.CASCADE, db_column='user_id', related_name='orders')`
- `address`: `models.ForeignKey('Address', on_delete=models.RESTRICT, db_column='address_id')`
- `payment_method`: `models.TextField()`
- `payment_status`: `models.TextField(default='Pending')`
- `order_status`: `models.TextField(default='Pending')`
- `total_amount`: `models.DecimalField(max_digits=10, decimal_places=2)`
- `razorpay_order_id`: `models.TextField(null=True, blank=True, unique=True)`
- `razorpay_payment_id`: `models.TextField(null=True, blank=True, unique=True)`
- `notes`: `models.JSONField(default=list, blank=True)`
- `timeline`: `models.JSONField(default=list, blank=True)`
- `shipment`: `models.JSONField(default=dict, blank=True)`
- `refunds`: `models.JSONField(default=list, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'orders'`, `managed = False`

### 12. `variables` (`public.variables`)
- `id`: `models.BigAutoField(primary_key=True)`
- `name`: `models.TextField(unique=True)`
- **Meta**: `db_table = 'variables'`, `managed = False`

### 13. `variable_values` (`public.variable_values`)
- `id`: `models.BigAutoField(primary_key=True)`
- `variable`: `models.ForeignKey('Variable', on_delete=models.CASCADE, db_column='variable_id', related_name='values')`
- `label`: `models.TextField()`
- `sort_order`: `models.IntegerField(default=0)`
- **Meta**: `db_table = 'variable_values'`, `managed = False`

### 14. `addresses` (`public.addresses`)
- `id`: `models.BigAutoField(primary_key=True)`
- `user`: `models.ForeignKey('Profile', on_delete=models.CASCADE, db_column='user_id', related_name='addresses')`
- `full_name`: `models.TextField(null=True, blank=True)`
- `phone`: `models.TextField(null=True, blank=True)`
- `alt_phone`: `models.TextField(null=True, blank=True)`
- `pincode`: `models.TextField()`
- `state`: `models.TextField()`
- `city`: `models.TextField()`
- `house_no`: `models.TextField(null=True, blank=True)`
- `road_area`: `models.TextField(null=True, blank=True)`
- `landmark`: `models.TextField(null=True, blank=True)`
- `address_line1`: `models.TextField(null=True, blank=True)`
- `address_line2`: `models.TextField(null=True, blank=True)`
- `country`: `models.TextField(default='India')`
- `address_type`: `models.TextField(default='home')`
- `is_default`: `models.BooleanField(default=False)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- `updated_at`: `models.DateTimeField(auto_now=True)`
- **Meta**: `db_table = 'addresses'`, `managed = False`

### 15. `order_items` (`public.order_items`)
- `id`: `models.BigAutoField(primary_key=True)`
- `order`: `models.ForeignKey('Order', on_delete=models.CASCADE, db_column='order_id', related_name='items')`
- `variant`: `models.ForeignKey('ProductVariant', on_delete=models.RESTRICT, db_column='variant_id')`
- `quantity`: `models.IntegerField(default=1)`
- `price_at_purchase`: `models.DecimalField(max_digits=10, decimal_places=2)`
- **Meta**: `db_table = 'order_items'`, `managed = False`

### 16. `variant_images` (`public.variant_images`)
- `id`: `models.BigAutoField(primary_key=True)`
- `variant`: `models.ForeignKey('ProductVariant', on_delete=models.CASCADE, db_column='variant_id', related_name='images')`
- `image_url`: `models.TextField()`
- `sort_order`: `models.IntegerField(default=0)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'variant_images'`, `managed = False`

### 17. `variant_value_pivot` (`public.variant_value_pivot`)
- `variant`: `models.ForeignKey('ProductVariant', on_delete=models.CASCADE, db_column='variant_id')`
- `variable_value`: `models.ForeignKey('VariableValue', on_delete=models.CASCADE, db_column='variable_value_id')`
- **Meta**: `db_table = 'variant_value_pivot'`, `unique_together = (('variant', 'variable_value'),)`, `managed = False`

### 18. `product_descriptions` (`public.product_descriptions`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='descriptions')`
- `short_description`: `models.TextField(null=True, blank=True)`
- `highlights`: `models.JSONField(default=list, blank=True)`
- `full_description`: `models.TextField(null=True, blank=True)`
- `wash_care`: `models.JSONField(default=list, blank=True)`
- `package_contents`: `models.JSONField(default=list, blank=True)`
- `specifications`: `models.JSONField(default=list, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'product_descriptions'`, `managed = False`

### 19. `product_inventory` (`public.product_inventory`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='inventory')`
- `sku`: `models.TextField(null=True, blank=True)`
- `manage_stock`: `models.BooleanField(default=True)`
- `stock_quantity`: `models.IntegerField(default=0)`
- `low_stock_threshold`: `models.IntegerField(default=5)`
- `stock_status`: `models.TextField(default='in_stock')`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- `updated_at`: `models.DateTimeField(auto_now=True)`
- **Meta**: `db_table = 'product_inventory'`, `managed = False`

### 20. `product_policies` (`public.product_policies`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='policies')`
- `return_policy`: `models.TextField(default='7 Days Return & Exchange')`
- `warranty_period`: `models.TextField(default='No Warranty')`
- `service_badges`: `models.JSONField(default=list, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'product_policies'`, `managed = False`

### 21. `product_shipping` (`public.product_shipping`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='shipping')`
- `weight`: `models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)`
- `length`: `models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)`
- `width`: `models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)`
- `height`: `models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)`
- `shipping_class`: `models.TextField(default='standard')`
- `package_type`: `models.TextField(default='box')`
- `fragile`: `models.BooleanField(default=False)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'product_shipping'`, `managed = False`

### 22. `product_tax` (`public.product_tax`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='tax')`
- `tax_class`: `models.TextField(default='standard')`
- `gst_rate`: `models.DecimalField(max_digits=5, decimal_places=2, default=0.00)`
- `hsn_code`: `models.TextField(null=True, blank=True)`
- `tax_included`: `models.BooleanField(default=False)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'product_tax'`, `managed = False`

### 23. `product_seo` (`public.product_seo`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='seo')`
- `meta_title`: `models.TextField(null=True, blank=True)`
- `meta_description`: `models.TextField(null=True, blank=True)`
- `canonical_url`: `models.TextField(null=True, blank=True)`
- `keywords`: `models.JSONField(default=list, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'product_seo'`, `managed = False`

### 24. `product_filters` (`public.product_filters`)
- `id`: `models.BigAutoField(primary_key=True)`
- `product`: `models.OneToOneField('Product', on_delete=models.CASCADE, db_column='product_id', related_name='filters')`
- `tags`: `models.JSONField(default=list, blank=True)`
- `fabric`: `models.TextField(null=True, blank=True)`
- `pattern`: `models.TextField(null=True, blank=True)`
- `sleeve`: `models.TextField(null=True, blank=True)`
- `neck`: `models.TextField(null=True, blank=True)`
- `fit`: `models.TextField(null=True, blank=True)`
- `occasion`: `models.TextField(null=True, blank=True)`
- `season`: `models.TextField(null=True, blank=True)`
- `color_family`: `models.TextField(null=True, blank=True)`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- **Meta**: `db_table = 'product_filters'`, `managed = False`

### 25. `refresh_tokens` (`public.refresh_tokens`)
- `id`: `models.BigAutoField(primary_key=True)`
- `user`: `models.ForeignKey('Profile', on_delete=models.CASCADE, db_column='user_id', related_name='refresh_tokens')`
- `token_hash`: `models.TextField(unique=True)`
- `expires_at`: `models.DateTimeField()`
- `created_at`: `models.DateTimeField(auto_now_add=True)`
- `revoked_at`: `models.DateTimeField(null=True, blank=True)`
- `replaced_by_hash`: `models.TextField(null=True, blank=True)`
- `user_agent`: `models.TextField(null=True, blank=True)`
- `ip_address`: `models.TextField(null=True, blank=True)`
- **Meta**: `db_table = 'refresh_tokens'`, `managed = False`

---

## 2. Integrity and Non-Destructive Principles
1. All models specify `managed = False` initially. Django migrations will NEVER generate `CREATE TABLE`, `DROP TABLE`, or `ALTER TABLE` against the live PostgreSQL database.
2. Exact column names (`db_column`) are preserved without snake_case conversion discrepancies.
3. Foreign keys mirror the exact database constraints and ON DELETE behaviors established by Drizzle ORM.

