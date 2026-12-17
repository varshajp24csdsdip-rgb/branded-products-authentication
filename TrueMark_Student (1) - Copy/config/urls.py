from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from products import web_views

urlpatterns = [
    path("", web_views.home, name="home"),
    path("register/", web_views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", web_views.dashboard, name="dashboard"),
    path("brands/new/", web_views.brand_create, name="brand-create"),
    path("products/new/", web_views.product_create, name="product-create"),
    path("products/<uuid:product_id>/", web_views.product_detail, name="product-record"),
    path("products/<uuid:product_id>/transfer/", web_views.product_transfer, name="product-transfer-page"),
    path("products/<uuid:product_id>/revoke/", web_views.product_revoke, name="product-revoke"),
    path("products/<uuid:product_id>/qr/", web_views.product_qr, name="product-qr"),
    path("verify/<uuid:product_id>/", web_views.verify_page, name="verify-page"),
    path("admin/", admin.site.urls),
    path("api/", include("products.urls")),
    path("api-auth/", include("rest_framework.urls")),
]
