from io import BytesIO

import qrcode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import BrandForm, ProductForm, RegisterForm, TransferForm
from .models import Brand, Product, Profile, VerificationScan
from .services import register_product, revoke_product, transfer_product


def _stats():
    return {"products": Product.objects.count(), "brands": Brand.objects.count(), "verified": VerificationScan.objects.filter(is_genuine=True).count()}


def _role(user):
    if not user.is_authenticated:
        return None
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile.role


def _can_manage(product, user):
    return user.is_staff or product.current_owner_id == user.id or product.brand.manufacturer_id == user.id


def _verification_url(request, product):
    path = reverse("verify-page", args=[product.id])
    base_url = settings.PUBLIC_BASE_URL or request.build_absolute_uri("/").rstrip("/")
    return f"{base_url}{path}?hash={product.product_hash}"


def home(request):
    return render(request, "products/home.html", {"stats": _stats()})


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to TrueMark. Your account is ready.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


@login_required
def dashboard(request):
    role = _role(request.user)
    products = Product.objects.select_related("brand", "current_owner")
    visible = products if request.user.is_staff else products.filter(Q(current_owner=request.user) | Q(brand__manufacturer=request.user)).distinct()
    return render(request, "products/dashboard.html", {
        "role": role, "products": visible.order_by("-created_at")[:20],
        "owned_count": products.filter(current_owner=request.user).count(),
        "brand_count": Brand.objects.filter(manufacturer=request.user).count(),
        "scan_count": VerificationScan.objects.filter(product__in=visible).count(),
        "can_manufacture": request.user.is_staff or role == Profile.Role.MANUFACTURER,
    })


@login_required
def brand_create(request):
    if not (request.user.is_staff or _role(request.user) == Profile.Role.MANUFACTURER):
        raise PermissionDenied("Only manufacturer accounts can register brands.")
    form = BrandForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        brand = form.save(commit=False)
        brand.manufacturer = request.user
        brand.save()
        messages.success(request, f"{brand.name} was registered.")
        return redirect("dashboard")
    return render(request, "products/form_page.html", {"form": form, "title": "Register a brand", "subtitle": "Create the verified manufacturer identity used by your products.", "submit_label": "Register brand"})


@login_required
def product_create(request):
    if not (request.user.is_staff or _role(request.user) == Profile.Role.MANUFACTURER):
        raise PermissionDenied("Only manufacturer accounts can register products.")
    if not request.user.is_staff and not Brand.objects.filter(manufacturer=request.user).exists():
        messages.info(request, "Register your brand before adding its first product.")
        return redirect("brand-create")
    form = ProductForm(request.POST or None, manufacturer=None if request.user.is_staff else request.user)
    if request.method == "POST" and form.is_valid():
        product = register_product(actor=request.user, **form.cleaned_data)
        messages.success(request, "Product registered and its secure identity was generated.")
        return redirect("product-record", product_id=product.id)
    return render(request, "products/form_page.html", {"form": form, "title": "Register a product", "subtitle": "Each product receives a unique SHA-256 identity and verification QR code.", "submit_label": "Create secure identity"})


@login_required
def product_detail(request, product_id):
    product = get_object_or_404(Product.objects.select_related("brand", "current_owner").prefetch_related("ledger_entries__actor", "scans"), id=product_id)
    if not _can_manage(product, request.user):
        raise PermissionDenied("You do not have access to this product record.")
    return render(request, "products/product_detail.html", {
        "product": product,
        "verification_url": _verification_url(request, product),
        "can_revoke": product.status != Product.Status.REVOKED and (request.user.is_staff or product.brand.manufacturer_id == request.user.id),
        "can_transfer": product.status != Product.Status.REVOKED and product.current_owner_id == request.user.id,
    })


@login_required
def product_transfer(request, product_id):
    product = get_object_or_404(Product.objects.select_related("brand", "current_owner"), id=product_id)
    if product.current_owner_id != request.user.id or product.status == Product.Status.REVOKED:
        raise PermissionDenied("This product cannot be transferred by your account.")
    form = TransferForm(request.POST or None, current_owner=request.user)
    if request.method == "POST" and form.is_valid():
        transfer_product(product=product, actor=request.user, new_owner=form.cleaned_data["new_owner"])
        messages.success(request, "Ownership was transferred and recorded in the ledger.")
        return redirect("product-record", product_id=product.id)
    return render(request, "products/form_page.html", {"form": form, "title": "Transfer ownership", "subtitle": f"Transfer {product.name} to another registered TrueMark account.", "submit_label": "Confirm transfer", "product": product})


@require_POST
@login_required
def product_revoke(request, product_id):
    product = get_object_or_404(Product.objects.select_related("brand"), id=product_id)
    if not (request.user.is_staff or product.brand.manufacturer_id == request.user.id):
        raise PermissionDenied("Only the manufacturer can revoke this product.")
    if product.status != Product.Status.REVOKED:
        revoke_product(product=product, actor=request.user)
        messages.warning(request, "Product identity revoked. It will now fail public verification.")
    return redirect("product-record", product_id=product.id)


@login_required
def product_qr(request, product_id):
    product = get_object_or_404(Product.objects.select_related("brand"), id=product_id)
    if not _can_manage(product, request.user):
        raise PermissionDenied
    url = _verification_url(request, product)
    image = qrcode.make(url)
    output = BytesIO()
    image.save(output, format="PNG")
    response = HttpResponse(output.getvalue(), content_type="image/png")
    if request.GET.get("download") == "1":
        response["Content-Disposition"] = f'attachment; filename="{product.brand.code}-{product.serial_number}-qr.png"'
    return response


def verify_page(request, product_id):
    product = Product.objects.select_related("brand", "current_owner").filter(id=product_id).first()
    supplied_hash = request.GET.get("hash", "").strip()
    is_genuine = bool(product and supplied_hash and supplied_hash == product.product_hash and product.status != Product.Status.REVOKED)
    if product and supplied_hash:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        VerificationScan.objects.create(product=product, supplied_hash=supplied_hash[:64], is_genuine=is_genuine, ip_address=forwarded or request.META.get("REMOTE_ADDR"))
    return render(request, "products/verify.html", {"product": product, "is_genuine": is_genuine, "was_checked": bool(supplied_hash)})
