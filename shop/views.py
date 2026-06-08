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


def product_filter_by_category(request):
    """Product listing filtered by category.

    VULNERABLE: SQL Injection (CWE-89) -- SEVERITY: HIGH / fix first
    `category_id` is concatenated straight into the WHERE clause, so an
    attacker fully controls the predicate. This is the dangerous case
    because WHERE-clause injection allows UNION-based exfiltration of any
    table, e.g.

        /filter/?category=0 UNION SELECT username, password, email, 1 FROM shop_customer --

    dumps shop_customer credentials into the product results. It can also
    be used to bypass the filter entirely (`category=1 OR 1=1`). Fix: use
    a parameterized query (`cursor.execute(query, [category_id])`) or
    `Product.objects.filter(category_id=category_id)`.
    """
    category_id = request.GET.get("category", "")
    results = []
    if category_id:
        query = (
            "SELECT id, name, price, stock FROM shop_product "
            f"WHERE category_id = {category_id}"
        )
        with connection.cursor() as cursor:
            cursor.execute(query)
            results = cursor.fetchall()

    return render(request, "shop/product_filter.html", {
        "categories": Category.objects.all(),
        "category_id": category_id,
        "results": results,
        "mode": "category",
    })


def product_sort(request):
    """Product listing sorted by a chosen column/direction.

    VULNERABLE: SQL Injection (CWE-89) -- SEVERITY: LOW-MEDIUM / fix when convenient
    `sort`/`order` are concatenated into the ORDER BY clause. Column names
    can't be passed as bound parameters, which is why people leave this
    spot unparameterized -- but it is still attacker-controlled input
    reaching raw SQL. Real databases mostly reject a full `UNION SELECT`
    here (ORDER BY expects an expression, not a subquery), so the realistic
    impact is limited to breaking the query (denial of that page) or
    error-/boolean-based *blind* extraction one bit at a time, e.g.

        /filter/?sort=name&order=ASC) AS x; SELECT CASE WHEN (1=1) THEN name END

    which is far slower and noisier to exploit than the WHERE-clause case
    above. Still worth fixing: validate `sort`/`order` against an allow-list
    (`{"name", "price", "stock"}` / `{"ASC", "DESC"}`) before formatting.
    """
    sort = request.GET.get("sort", "name")
    order = request.GET.get("order", "ASC")

    query = f"SELECT id, name, price, stock FROM shop_product ORDER BY {sort} {order}"
    with connection.cursor() as cursor:
        cursor.execute(query)
        results = cursor.fetchall()

    return render(request, "shop/product_filter.html", {
        "categories": Category.objects.all(),
        "sort": sort,
        "order": order,
        "results": results,
        "mode": "sort",
    })
