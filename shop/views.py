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


def product_search(request):
    """Product search by keyword.

    VULNERABLE: SQL Injection (CWE-89)
    The search keyword is dropped straight into the LIKE clause and the
    columns are returned to the template as raw tuples, which makes this a
    classic UNION-based injection point. For example searching for

        ' UNION SELECT username, password, email, 1, 1, 1 FROM shop_customer --

    appends a second SELECT whose columns line up with the product query,
    so customer credentials are rendered on the results page alongside
    products.
    """
    keyword = request.GET.get("q", "")
    results = []
    if keyword:
        query = (
            "SELECT id, name, description, price, stock, category_id "
            "FROM shop_product "
            f"WHERE name LIKE '%{keyword}%' OR description LIKE '%{keyword}%'"
        )
        with connection.cursor() as cursor:
            cursor.execute(query)
            results = cursor.fetchall()

    return render(request, "shop/product_search.html", {"keyword": keyword, "results": results})
