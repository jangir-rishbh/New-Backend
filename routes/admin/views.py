"""
Backward-compatibility re-export module.
All views have been cleanly extracted into modular feature sub-packages:
- routes.admin.products
- routes.admin.categories
- routes.admin.brands
- routes.admin.variables
- routes.admin.orders
- routes.admin.users
- routes.admin.upload
- routes.admin.cache
"""

from .urls import AdminRootView

from .products.views import (
    AdminProductListView,
    AdminProductDetailView,
    AdminProductBulkDeleteView,
    AdminProductSeedCatalogView,
    AdminVariantListView,
    AdminVariantDetailView,
)

from .categories.views import (
    AdminCategoryListView,
    AdminCategoryDetailView,
)

from .brands.views import (
    AdminBrandListView,
    AdminBrandDetailView,
)

from .variables.views import (
    AdminVariableListView,
    AdminVariableDetailView,
)

from .orders.views import (
    to_admin_order_detail,
    AdminOrderListView,
    AdminOrderDetailView,
    AdminOrderStatusView,
    AdminOrderPaymentStatusView,
    AdminOrderNotesView,
    AdminOrderShipmentView,
    AdminOrderCodView,
    AdminOrderRefundView,
)

from .users.views import (
    AdminUserListView,
    AdminUserDetailView,
)

from .upload.views import (
    AdminUploadImageView,
)

from .cache.views import (
    AdminCacheStatusView,
    AdminCacheMetricsView,
    AdminCacheSettingsView,
    AdminCacheClearAllView,
    AdminCacheClearProductView,
    AdminCacheActivityView,
)
