from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from products.models import Brand, Product, Profile
from products.services import register_product


class Command(BaseCommand):
    help = "Create idempotent demonstration accounts, a brand, and a verifiable product."

    def handle(self, *args, **options):
        User = get_user_model()
        manufacturer, created = User.objects.get_or_create(
            username="manufacturer",
            defaults={"first_name": "Demo", "last_name": "Manufacturer", "email": "manufacturer@example.com"},
        )
        if created:
            manufacturer.set_password("Demo@12345")
            manufacturer.save()
        Profile.objects.update_or_create(user=manufacturer, defaults={"role": Profile.Role.MANUFACTURER, "organization": "Acme Originals"})

        customer, created = User.objects.get_or_create(
            username="customer",
            defaults={"first_name": "Demo", "last_name": "Customer", "email": "customer@example.com"},
        )
        if created:
            customer.set_password("Demo@12345")
            customer.save()
        Profile.objects.update_or_create(user=customer, defaults={"role": Profile.Role.CUSTOMER})

        brand, _ = Brand.objects.get_or_create(name="Acme Originals", defaults={"code": "ACME", "manufacturer": manufacturer})
        dataset = [
            ("Smart Travel Watch", "Electronics", "DEMO-0001", date(2026, 8, 20), None),
            ("Wireless Earbuds Pro", "Electronics", "DEMO-0002", date(2026, 8, 18), None),
            ("Classic Leather Wallet", "Accessories", "DEMO-0003", date(2026, 8, 15), None),
            ("Organic Face Serum", "Beauty", "DEMO-0004", date(2026, 8, 12), date(2028, 8, 12)),
            ("Vitamin C Tablets", "Healthcare", "DEMO-0005", date(2026, 8, 10), date(2028, 2, 10)),
            ("Premium Coffee Beans", "Food & Beverage", "DEMO-0006", date(2026, 8, 8), date(2027, 8, 8)),
            ("Running Shoes X1", "Footwear", "DEMO-0007", date(2026, 8, 5), None),
            ("Stainless Steel Bottle", "Home & Kitchen", "DEMO-0008", date(2026, 8, 2), None),
        ]
        products = []
        for index, (name, category, serial, manufactured, expires) in enumerate(dataset, start=1):
            product = Product.objects.filter(serial_number=serial).first()
            if not product:
                product = register_product(
                    actor=manufacturer, brand=brand, name=name, category=category,
                    batch_number=f"BATCH-2026-{index:02d}", serial_number=serial,
                    manufactured_at=manufactured, expires_at=expires,
                )
            products.append(product)
        product = products[0]
        self.stdout.write(self.style.SUCCESS(f"Demo dataset is ready ({len(products)} products)."))
        self.stdout.write("Manufacturer: manufacturer / Demo@12345")
        self.stdout.write("Customer: customer / Demo@12345")
        self.stdout.write(f"Product ID: {product.id}")
        self.stdout.write(f"Security hash: {product.product_hash}")
