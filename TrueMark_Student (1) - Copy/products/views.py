from django.db import models
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from .models import Brand, Product, VerificationScan
from .serializers import BrandSerializer, ProductSerializer, TransferSerializer


class BrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.select_related("manufacturer").all()
    serializer_class = BrandSerializer

    def perform_create(self, serializer):
        profile = getattr(self.request.user, "profile", None)
        if not self.request.user.is_staff and (not profile or profile.role != "manufacturer"):
            raise PermissionDenied("Only manufacturer accounts can register brands.")
        serializer.save(manufacturer=self.request.user)


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related("brand", "current_owner").prefetch_related("ledger_entries")
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(
            models.Q(current_owner=self.request.user) | models.Q(brand__manufacturer=self.request.user)
        ).distinct()

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def transfer(self, request, pk=None):
        product = self.get_object()
        serializer = TransferSerializer(data=request.data, context={"request": request, "product": product})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ProductSerializer(product, context={"request": request}).data)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def verify_product(request, product_id):
    product = Product.objects.select_related("brand", "current_owner").filter(id=product_id).first()
    supplied_hash = request.query_params.get("hash", "")
    is_genuine = bool(product and supplied_hash == product.product_hash and product.status != Product.Status.REVOKED)
    if product:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        VerificationScan.objects.create(
            product=product,
            supplied_hash=supplied_hash[:64],
            is_genuine=is_genuine,
            ip_address=forwarded or request.META.get("REMOTE_ADDR"),
        )
    data = {"is_genuine": is_genuine, "message": "Genuine product" if is_genuine else "Product could not be authenticated"}
    if is_genuine:
        data["product"] = ProductSerializer(product, context={"request": request}).data
    return Response(data, status=status.HTTP_200_OK)
