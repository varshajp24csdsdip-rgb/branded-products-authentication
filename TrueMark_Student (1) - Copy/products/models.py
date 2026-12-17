import hashlib
import json
import uuid

from django.conf import settings
from django.db import models


class Profile(models.Model):
    class Role(models.TextChoices):
        MANUFACTURER = "manufacturer", "Manufacturer"
        DISTRIBUTOR = "distributor", "Distributor"
        RETAILER = "retailer", "Retailer"
        CUSTOMER = "customer", "Customer"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="profile", on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    organization = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=30, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class Brand(models.Model):
    name = models.CharField(max_length=160, unique=True)
    code = models.CharField(max_length=20, unique=True)
    manufacturer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SOLD = "sold", "Sold"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    brand = models.ForeignKey(Brand, related_name="products", on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=100)
    batch_number = models.CharField(max_length=80)
    serial_number = models.CharField(max_length=120, unique=True)
    manufactured_at = models.DateField()
    expires_at = models.DateField(null=True, blank=True)
    current_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="owned_products", on_delete=models.PROTECT
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    product_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.product_hash:
            payload = f"{self.id}|{self.brand_id}|{self.serial_number}|{self.batch_number}|{self.manufactured_at}"
            self.product_hash = hashlib.sha256(payload.encode()).hexdigest()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.brand.code}-{self.serial_number}"


class LedgerEntry(models.Model):
    class Action(models.TextChoices):
        REGISTER = "register", "Register"
        TRANSFER = "transfer", "Transfer"
        REVOKE = "revoke", "Revoke"

    product = models.ForeignKey(Product, related_name="ledger_entries", on_delete=models.PROTECT)
    action = models.CharField(max_length=20, choices=Action.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    payload = models.JSONField(default=dict)
    previous_hash = models.CharField(max_length=64, blank=True)
    entry_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.entry_hash:
            previous = LedgerEntry.objects.order_by("-id").first()
            self.previous_hash = previous.entry_hash if previous else ""
            content = json.dumps(self.payload, sort_keys=True, default=str)
            raw = f"{self.product_id}|{self.action}|{self.actor_id}|{self.previous_hash}|{content}"
            self.entry_hash = hashlib.sha256(raw.encode()).hexdigest()
        super().save(*args, **kwargs)


class VerificationScan(models.Model):
    product = models.ForeignKey(Product, related_name="scans", on_delete=models.CASCADE)
    is_genuine = models.BooleanField()
    supplied_hash = models.CharField(max_length=64)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    scanned_at = models.DateTimeField(auto_now_add=True)
