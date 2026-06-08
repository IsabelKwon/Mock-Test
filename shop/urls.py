from django.urls import path

from . import views

urlpatterns = [
    path("", views.product_list, name="product_list"),
    path("product/<int:product_id>/", views.product_detail, name="product_detail"),
    path("filter/category/", views.product_filter_by_category, name="product_filter_by_category"),
    path("filter/sort/", views.product_sort, name="product_sort"),
]
