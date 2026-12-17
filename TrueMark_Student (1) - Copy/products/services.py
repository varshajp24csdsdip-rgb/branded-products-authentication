from django.db import transaction

from .models import LedgerEntry, Product


@transaction.atomic
def register_product(*, actor, **product_data):
    product = Product.objects.create(current_owner=actor, **product_data)
    LedgerEntry.objects.create(
        product=product,
        action=LedgerEntry.Action.REGISTER,
        actor=actor,
        payload={"product_hash": product.product_hash, "owner_id": actor.id},
    )
    return product


@transaction.atomic
def transfer_product(*, product, actor, new_owner):
    if product.current_owner_id != actor.id:
        raise PermissionError("Only the current owner can transfer this product.")
    old_owner_id = product.current_owner_id
    product.current_owner = new_owner
    product.save(update_fields=["current_owner"])
    LedgerEntry.objects.create(
        product=product,
        action=LedgerEntry.Action.TRANSFER,
        actor=actor,
        payload={"from_user_id": old_owner_id, "to_user_id": new_owner.id},
    )
    return product


@transaction.atomic
def revoke_product(*, product, actor):
    product.status = Product.Status.REVOKED
    product.save(update_fields=["status"])
    LedgerEntry.objects.create(
        product=product,
        action=LedgerEntry.Action.REVOKE,
        actor=actor,
        payload={"reason": "Revoked by manufacturer"},
    )
    return product
