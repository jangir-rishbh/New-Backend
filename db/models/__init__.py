"""
Central Database Models Hub.
Exports all models from their respective route domains for 100% backward compatibility.
"""

# 1. Categories & Brands
from routes.categories.models import (
    Category,
    Brand,
    CategoryVariable,
    CategoryAttribute,
)

# 2. Authentication, Users & Security
from routes.auth.models import (
    Profile,
    AdminUser,
    UserDetail,
    RefreshToken,
)

# 3. Addresses
from routes.addresses.models import (
    Address,
)

# 4. Products, Variants & Metadata
from routes.products.models import (
    Product,
    ProductVariant,
    VariantSize,
    VariantImage,
    ProductDescription,
    ProductInventory,
    ProductPolicy,
    ProductShipping,
    ProductFilter,
    Variable,
    VariableValue,
    VariantValuePivot,
    Attribute,
    AttributeValue,
)

# 5. Cart & Wishlist
from routes.cart.models import (
    Cart,
)
from routes.wishlist.models import (
    Wishlist,
)

# 6. Orders & Fulfillment
from routes.orders.models import (
    Order,
    OrderItem,
)

# 7. Delivery & Shipping Zones
from routes.delivery.models import (
    ShippingSetting,
    DeliveryZone,
)

__all__ = [
    # Categories & Brands
    "Category",
    "Brand",
    "CategoryVariable",
    "CategoryAttribute",
    # Auth
    "Profile",
    "AdminUser",
    "UserDetail",
    "RefreshToken",
    # Addresses
    "Address",
    # Products
    "Product",
    "ProductVariant",
    "VariantSize",
    "VariantImage",
    # Product Meta
    "ProductDescription",
    "ProductInventory",
    "ProductPolicy",
    "ProductShipping",
    "ProductFilter",
    # Variables
    "Variable",
    "VariableValue",
    "VariantValuePivot",
    # Attributes
    "Attribute",
    "AttributeValue",
    # Cart & Wishlist
    "Cart",
    "Wishlist",
    # Orders
    "Order",
    "OrderItem",
    # Delivery & Shipping
    "ShippingSetting",
    "DeliveryZone",
]
