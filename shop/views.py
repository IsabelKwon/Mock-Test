from django.db import connection
from django.shortcuts import get_object_or_404, render

from .models import Category, Product


def product_list(request):
    products = Product.objects.select_related("category").all()
    categories = Category.objects.all()
    return render(request, "shop/product_list.html", {
        "products": products,
        "categories": categories,
    })


def product_detail(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    return render(request, "shop/product_detail.html", {"product": product})


def login_view(request):
    """Customer login.

    VULNERABLE: SQL Injection (CWE-89)
    The username/password are concatenated directly into the query string
    instead of being passed as bound parameters, so an attacker can submit
    something like   username = admin' --   to comment out the password
    check and log in without knowing the password (classic auth bypass).
    """
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "")
        password = request.POST.get("password", "")

        query = (
            "SELECT id, username FROM shop_customer "
            f"WHERE username = '{username}' AND password = '{password}'"
        )
        with connection.cursor() as cursor:
            cursor.execute(query)
            row = cursor.fetchone()

        if row:
            request.session["customer_id"] = row[0]
            request.session["customer_username"] = row[1]
            return render(request, "shop/login.html", {"logged_in_as": row[1]})
        error = "아이디 또는 비밀번호가 올바르지 않습니다."

    return render(request, "shop/login.html", {"error": error})
