# shop/product_list_service.py
#
# 상품 목록 / 주문 내역 / 장바구니 / 재고 업데이트 서비스
# Django E-Commerce 백엔드 — 상품 및 주문 데이터 조회 레이어
#
# [데모] N+1 Query 위반 패턴 포함 파일
# 각 위반 패턴은 참조 문서(N1_Query_Django_Ecommerce.docx)의 섹션 번호로 표시

from django.http import JsonResponse

from shop.models import Category, Product


# ---------------------------------------------------------------------------
# 1. 상품 목록 조회
# ---------------------------------------------------------------------------

def get_product_list_with_category(category_id: int | None = None) -> list:
    """
    상품 목록과 함께 카테고리명, 리뷰 수를 반환한다.

    [위반 §4-1] ForeignKey 접근 시 N+1
      - select_related() 없이 루프 안에서 p.category 접근
      - 상품 N개 조회 시 카테고리 조회 쿼리가 N번 추가 발생
    [위반 §4-2] ManyToMany / 역방향 FK 접근 시 N+1
      - prefetch_related() 없이 루프 안에서 p.reviews.count() 호출
      - 상품마다 별도 COUNT 쿼리 발생
    """
    if category_id:
        products = Product.objects.filter(category_id=category_id, stock__gt=0)
    else:
        products = Product.objects.filter(stock__gt=0)  # ❌ select_related 없음

    result = []
    for p in products:
        result.append({
            "id": p.id,
            "name": p.name,
            "price": str(p.price),
            "stock": p.stock,
            "category_name": p.category.name,  # ❌ N+1: ForeignKey 접근마다 쿼리
        })

    return result


def get_product_list_with_tags(is_active: bool = True) -> list:
    """
    상품 목록과 태그, 이미지 URL 목록을 반환한다.

    [위반 §4-2] ManyToMany / 역방향 FK 접근 시 N+1
      - prefetch_related() 없이 루프 안에서 p.tags.all() 반복 호출
      - 상품 수 N개면 tags 조회 쿼리 N번 추가 발생
    [위반 §4-1] ForeignKey 접근 시 N+1
      - p.category.name 접근으로 카테고리 쿼리 N번 추가 발생
    """
    products = Product.objects.filter(stock__gt=0)  # ❌ prefetch_related 없음

    result = []
    for p in products:
        # ❌ N+1: 루프 안에서 역방향 관계 접근마다 쿼리 발생
        tags = list(p.tags.values_list("name", flat=True)) if hasattr(p, "tags") else []
        result.append({
            "id": p.id,
            "name": p.name,
            "price": str(p.price),
            "category": p.category.name,  # ❌ N+1: ForeignKey 접근
            "tags": tags,                  # ❌ N+1: M2M 접근
        })

    return result


# ---------------------------------------------------------------------------
# 2. 주문 내역 조회
# ---------------------------------------------------------------------------

def get_order_list_for_admin() -> list:
    """
    관리자용 주문 목록을 반환한다.
    주문별로 고객명, 상품 목록, 배송 상태를 포함한다.

    [위반 §4-1] ForeignKey 접근 시 N+1
      - select_related() 없이 루프 안에서 order.customer 접근
      - 주문 N건이면 customer 조회 쿼리 N번 추가
    [위반 §4-2] 역방향 FK 접근 시 N+1
      - prefetch_related() 없이 루프 안에서 order.items.all() 접근
      - 주문 N건이면 items 조회 쿼리 N번 추가
    """
    # 순환 참조 방지를 위해 지역 임포트 (모델 미정의 시에도 동작)
    try:
        from shop.models import Order  # type: ignore[attr-defined]
    except ImportError:
        return []

    orders = Order.objects.all().order_by("-created_at")  # ❌ select_related 없음

    result = []
    for order in orders:
        # ❌ N+1: ForeignKey(customer) 접근마다 별도 쿼리
        customer_name = order.customer.username

        # ❌ N+1: 역방향 FK(items) 접근마다 별도 쿼리
        item_names = [item.product.name for item in order.items.all()]

        result.append({
            "order_id": order.id,
            "customer": customer_name,
            "items": item_names,
            "total": str(order.total_price),
            "status": order.status,
        })

    return result


def get_customer_order_history(customer_id: int) -> list:
    """
    특정 고객의 주문 내역을 반환한다.

    [위반 §4-1] ForeignKey 접근 시 N+1
      - 루프 안에서 order.shipping_address 접근 (FK)
    [위반 §4-3] values() / values_list() 미활용
      - 모델 인스턴스 전체를 로드하면서 필요한 필드(id, status, total)만 쓰는 비효율
    """
    try:
        from shop.models import Order  # type: ignore[attr-defined]
    except ImportError:
        return []

    # ❌ select_related 없음 + 전체 모델 로드 (values() 미사용)
    orders = Order.objects.filter(customer_id=customer_id).order_by("-created_at")

    result = []
    for order in orders:
        # ❌ N+1: shipping_address ForeignKey 접근마다 별도 쿼리
        address = getattr(order, "shipping_address", None)
        city = address.city if address else ""

        result.append({
            "order_id": order.id,
            "status": order.status,
            "total": str(order.total_price),
            "city": city,
        })

    return result


# ---------------------------------------------------------------------------
# 3. 장바구니 렌더링
# ---------------------------------------------------------------------------

def render_cart(customer_id: int) -> dict:
    """
    고객의 장바구니를 렌더링한다.

    [위반 §4-5] 불필요한 count() / exists() 중복 호출
      - 동일 QuerySet을 변수에 저장하지 않고 exists(), count(), 루프를 각각 호출
      - 같은 데이터에 3번 쿼리 발생
    [위반 §4-1] ForeignKey 접근 시 N+1
      - select_related() 없이 루프 안에서 item.product 접근
    """
    try:
        from shop.models import CartItem  # type: ignore[attr-defined]
    except ImportError:
        return {"items": [], "count": 0, "total": "0"}

    # ❌ QuerySet을 변수에 저장하지 않고 세 번 별도 평가
    if CartItem.objects.filter(cart__customer_id=customer_id).exists():  # ❌ 쿼리 1번
        count = CartItem.objects.filter(                                  # ❌ 쿼리 2번
            cart__customer_id=customer_id
        ).count()
        items = CartItem.objects.filter(cart__customer_id=customer_id)   # ❌ 쿼리 3번

        total = 0
        serialized = []
        for item in items:
            # ❌ N+1: select_related 없이 루프 안에서 product FK 접근
            product = item.product
            total += product.price * item.quantity
            serialized.append({
                "product_id": product.id,
                "product_name": product.name,
                "price": str(product.price),
                "quantity": item.quantity,
            })

        return {"items": serialized, "count": count, "total": str(total)}

    return {"items": [], "count": 0, "total": "0"}


# ---------------------------------------------------------------------------
# 4. 재고 업데이트
# ---------------------------------------------------------------------------

def update_stock_one_by_one(stock_updates: list[dict]) -> dict:
    """
    상품 재고를 개별적으로 업데이트한다.
    stock_updates = [{"product_id": 1, "quantity": 10}, ...]

    [위반 §4-4] bulk 메서드 미사용
      - 루프 안에서 개별 product.save() 반복 호출
      - 1,000개 상품 업데이트 시 1,000번 UPDATE 쿼리 발생
      - bulk_update()로 단일 쿼리 처리 가능
    """
    updated = 0
    errors = []

    for update in stock_updates:
        try:
            # ❌ 루프 안에서 개별 DB 조회 + save() — N번 쿼리
            product = Product.objects.get(id=update["product_id"])
            product.stock = update["quantity"]
            product.save()  # ❌ 매 반복마다 UPDATE 쿼리 1번
            updated += 1
        except Product.DoesNotExist:
            errors.append(update["product_id"])

    return {"updated": updated, "not_found": errors}


def create_products_from_import(product_data_list: list[dict]) -> int:
    """
    외부 데이터 임포트로 상품을 일괄 생성한다.

    [위반 §4-4] bulk 메서드 미사용
      - 루프 안에서 Product.objects.create() 반복 호출
      - 상품 500개 임포트 시 500번 INSERT 쿼리 발생
      - bulk_create()로 단일 쿼리 처리 가능
    """
    created_count = 0

    for data in product_data_list:
        try:
            # ❌ 루프 안에서 개별 create() — N번 INSERT 쿼리
            Product.objects.create(
                name=data["name"],
                price=data["price"],
                stock=data.get("stock", 0),
                description=data.get("description", ""),
                category_id=data["category_id"],
            )
            created_count += 1
        except Exception:
            continue

    return created_count


def get_out_of_stock_product_ids() -> list[int]:
    """
    재고 부족 상품 ID 목록을 반환한다.

    [위반 §4-3] values() / values_list() 미활용
      - ID만 필요한데 전체 모델 인스턴스를 로드
      - description 등 큰 텍스트 필드까지 DB에서 전송하는 비효율
    """
    # ❌ ID만 필요한데 전체 모델 로드 — values_list('id', flat=True) 미사용
    products = Product.objects.filter(stock=0)
    return [p.id for p in products]  # ❌ 전체 인스턴스 로드 후 id만 추출
