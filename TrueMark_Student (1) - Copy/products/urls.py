from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BrandViewSet, ProductViewSet, verify_product

router = DefaultRouter()
router.register("brands", BrandViewSet)
router.register("products", ProductViewSet)

urlpatterns = [
    path("", include(router.urls)),
    path("verify/<uuid:product_id>/", verify_product, name="verify-product"),
]

