from django.core.management.base import BaseCommand

from shop.models import Category, Customer, Product


class Command(BaseCommand):
    help = "Seed the database with demo categories, products, and customers."

    def handle(self, *args, **options):
        electronics, _ = Category.objects.get_or_create(name="전자기기")
        books, _ = Category.objects.get_or_create(name="도서")
        clothing, _ = Category.objects.get_or_create(name="의류")

        products = [
            ("무선 이어폰", electronics, 89000, 50),
            ("기계식 키보드", electronics, 129000, 30),
            ("파이썬 입문서", books, 25000, 100),
            ("장고 실전 가이드", books, 32000, 40),
            ("후드 집업", clothing, 59000, 20),
            ("청바지", clothing, 49000, 25),
        ]
        for name, category, price, stock in products:
            Product.objects.get_or_create(
                name=name,
                defaults={"category": category, "price": price, "stock": stock,
                          "description": f"{name} 상품 설명입니다."},
            )

        Customer.objects.get_or_create(
            username="alice", defaults={"password": "alice123", "email": "alice@example.com"}
        )
        Customer.objects.get_or_create(
            username="bob", defaults={"password": "bobpass", "email": "bob@example.com"}
        )

        self.stdout.write(self.style.SUCCESS("Seed data created."))
