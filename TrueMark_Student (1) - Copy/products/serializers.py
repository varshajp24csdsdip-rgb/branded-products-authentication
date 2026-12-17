from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import Brand, LedgerEntry, Product, VerificationScan

User = get_user_model()


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "code", "manufacturer", "created_at"]
        read_only_fields = ["manufacturer", "created_at"]


class LedgerEntrySerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = LedgerEntry
        fields = ["action", "actor_name", "payload", "previous_hash", "entry_hash", "created_at"]


class ProductSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    owner_name = serializers.CharField(source="current_owner.username", read_only=True)
    verification_url = serializers.SerializerMethodField()
    ledger_entries = LedgerEntrySerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "brand", "brand_name", "name", "category", "batch_number", "serial_number",
            "manufactured_at", "expires_at", "current_owner", "owner_name", "status",
            "product_hash", "verification_url", "ledger_entries", "created_at",
        ]
        read_only_fields = ["current_owner", "status", "product_hash", "created_at"]

    def get_verification_url(self, product):
        request = self.context.get("request")
        path = f"/verify/{product.id}/?hash={product.product_hash}"
        return request.build_absolute_uri(path) if request else path

    def validate_brand(self, brand):
        request = self.context.get("request")
        if request and not request.user.is_staff and brand.manufacturer_id != request.user.id:
            raise serializers.ValidationError("You can only register products for your own brand.")
        return brand

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        product = Product.objects.create(current_owner=user, **validated_data)
        LedgerEntry.objects.create(
            product=product,
            action=LedgerEntry.Action.REGISTER,
            actor=user,
            payload={"product_hash": product.product_hash, "owner_id": user.id},
        )
        return product


class TransferSerializer(serializers.Serializer):
    new_owner = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    def validate(self, attrs):
        product = self.context["product"]
        if product.current_owner != self.context["request"].user:
            raise serializers.ValidationError("Only the current owner can transfer this product.")
        if attrs["new_owner"] == product.current_owner:
            raise serializers.ValidationError("The new owner must be different.")
        return attrs

    @transaction.atomic
    def save(self):
        product = self.context["product"]
        old_owner = product.current_owner
        product.current_owner = self.validated_data["new_owner"]
        product.save(update_fields=["current_owner"])
        LedgerEntry.objects.create(
            product=product,
            action=LedgerEntry.Action.TRANSFER,
            actor=old_owner,
            payload={"from_user_id": old_owner.id, "to_user_id": product.current_owner_id},
        )
        return product


class VerificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = VerificationScan
        fields = ["is_genuine", "scanned_at"]
