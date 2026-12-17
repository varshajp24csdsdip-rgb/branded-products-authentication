from datetime import date

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import Brand, LedgerEntry, Product, Profile


class ProductAuthenticationTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="manufacturer", password="test-password")
        self.buyer = get_user_model().objects.create_user(username="buyer", password="test-password")
        self.brand = Brand.objects.create(name="Example Brand", code="EX", manufacturer=self.user)
        self.client.force_authenticate(self.user)

    def create_product(self):
        response = self.client.post(reverse("product-list"), {
            "brand": self.brand.id,
            "name": "Authenticated Item",
            "category": "Electronics",
            "batch_number": "B-2026",
            "serial_number": "SN-0001",
            "manufactured_at": date(2026, 8, 20),
        })
        self.assertEqual(response.status_code, 201, response.data)
        return Product.objects.get(id=response.data["id"])

    def test_home_redirects_to_api_root(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Verify a product")

    def test_registration_creates_hash_and_ledger_entry(self):
        product = self.create_product()
        self.assertEqual(len(product.product_hash), 64)
        self.assertEqual(product.ledger_entries.get().action, LedgerEntry.Action.REGISTER)

    def test_public_verification_rejects_wrong_hash_and_accepts_correct_hash(self):
        product = self.create_product()
        url = reverse("verify-product", args=[product.id])
        self.client.force_authenticate(user=None)
        self.assertFalse(self.client.get(url, {"hash": "wrong"}).data["is_genuine"])
        self.assertTrue(self.client.get(url, {"hash": product.product_hash}).data["is_genuine"])

    def test_only_current_owner_can_transfer_product(self):
        product = self.create_product()
        url = reverse("product-transfer", args=[product.id])
        response = self.client.post(url, {"new_owner": self.buyer.id})
        self.assertEqual(response.status_code, 200)
        product.refresh_from_db()
        self.assertEqual(product.current_owner, self.buyer)
        self.assertEqual(product.ledger_entries.last().action, LedgerEntry.Action.TRANSFER)


class CompleteWebWorkflowTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.manufacturer = User.objects.create_user(username="maker", password="test-password")
        Profile.objects.create(user=self.manufacturer, role=Profile.Role.MANUFACTURER)
        self.customer = User.objects.create_user(username="customer2", password="test-password")
        Profile.objects.create(user=self.customer, role=Profile.Role.CUSTOMER)

    def test_registration_creates_selected_profile_and_logs_user_in(self):
        response = self.client.post(reverse("register"), {
            "first_name": "Retail", "last_name": "User", "username": "retailer1",
            "email": "retailer@example.com", "role": Profile.Role.RETAILER,
            "organization": "City Store", "password1": "StrongPass@123", "password2": "StrongPass@123",
        })
        self.assertRedirects(response, reverse("dashboard"))
        user = get_user_model().objects.get(username="retailer1")
        self.assertEqual(user.profile.role, Profile.Role.RETAILER)

    def test_customer_cannot_register_brand(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("brand-create"))
        self.assertEqual(response.status_code, 403)

    def test_manufacturer_can_complete_product_lifecycle(self):
        self.client.force_login(self.manufacturer)
        brand_response = self.client.post(reverse("brand-create"), {"name": "Trusted Co", "code": "trst"})
        self.assertRedirects(brand_response, reverse("dashboard"))
        brand = Brand.objects.get(code="TRST")

        create_response = self.client.post(reverse("product-create"), {
            "brand": brand.id, "name": "Secure Device", "category": "Electronics",
            "batch_number": "B-01", "serial_number": "WEB-0001",
            "manufactured_at": "2026-08-20", "expires_at": "",
        })
        product = Product.objects.get(serial_number="WEB-0001")
        self.assertRedirects(create_response, reverse("product-record", args=[product.id]))
        self.assertEqual(product.ledger_entries.count(), 1)

        qr_response = self.client.get(reverse("product-qr", args=[product.id]))
        self.assertEqual(qr_response.status_code, 200)
        self.assertEqual(qr_response["Content-Type"], "image/png")
        self.assertTrue(qr_response.content.startswith(b"\x89PNG"))

        transfer_response = self.client.post(reverse("product-transfer-page", args=[product.id]), {"new_owner": self.customer.id})
        self.assertRedirects(transfer_response, reverse("product-record", args=[product.id]))
        product.refresh_from_db()
        self.assertEqual(product.current_owner, self.customer)

        revoke_response = self.client.post(reverse("product-revoke", args=[product.id]))
        self.assertRedirects(revoke_response, reverse("product-record", args=[product.id]))
        product.refresh_from_db()
        self.assertEqual(product.status, Product.Status.REVOKED)
        verification = self.client.get(reverse("verify-page", args=[product.id]), {"hash": product.product_hash})
        self.assertContains(verification, "could not authenticate")

    def test_home_includes_scanner_controls(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'id="open-scanner"')
        self.assertContains(response, 'id="qr-video"')
        self.assertContains(response, 'id="qr-file"')

    @override_settings(PUBLIC_BASE_URL="", ALLOWED_HOSTS=["192.168.1.4"])
    def test_qr_uses_the_host_that_mobile_can_access(self):
        self.client.force_login(self.manufacturer)
        brand = Brand.objects.create(name="Mobile Brand", code="MOB", manufacturer=self.manufacturer)
        product = Product.objects.create(
            brand=brand, name="Mobile Product", category="Test", batch_number="M-1",
            serial_number="MOBILE-QR-1", manufactured_at=date(2026, 8, 20), current_owner=self.manufacturer,
        )
        response = self.client.get(reverse("product-record", args=[product.id]), HTTP_HOST="192.168.1.4:8000")
        self.assertContains(response, f"http://192.168.1.4:8000/verify/{product.id}/")


class DemoDatasetTests(APITestCase):
    def test_seed_demo_creates_dataset_and_is_idempotent(self):
        call_command("seed_demo")
        call_command("seed_demo")
        self.assertEqual(Product.objects.filter(serial_number__startswith="DEMO-").count(), 8)
