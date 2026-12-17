from django.contrib import admin

from .models import Brand, LedgerEntry, Product, Profile, VerificationScan


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "organization"]
    list_filter = ["role"]
    search_fields = ["user__username", "user__email", "organization"]


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "manufacturer", "created_at"]
    search_fields = ["name", "code"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "serial_number", "brand", "current_owner", "status"]
    list_filter = ["status", "category", "brand"]
    search_fields = ["name", "serial_number", "product_hash"]
    readonly_fields = ["product_hash", "created_at"]


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ["product", "action", "actor", "created_at"]
    readonly_fields = ["previous_hash", "entry_hash", "created_at"]


@admin.register(VerificationScan)
class VerificationScanAdmin(admin.ModelAdmin):
    list_display = ["product", "is_genuine", "ip_address", "scanned_at"]
    list_filter = ["is_genuine"]
