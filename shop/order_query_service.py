# shop/order_query_service.py
#
# 주문 조회 / 상품 검색 / 정렬 / 로그인 처리 서비스
# Django E-Commerce 백엔드 — 주문 관련 데이터 접근 레이어
#
# [데모] SQL Injection 위반 패턴 포함 파일
# 각 위반 패턴은 참조 문서(SQL_Injection_Django_Ecommerce_v4.docx)의 섹션 번호로 표시

from django.db import connection
from django.http import JsonResponse

from shop.models import Customer, Product


# ---------------------------------------------------------------------------
# 1. 주문 상세 조회
# ---------------------------------------------------------------------------

def get_order_detail(order_id: str, user_id: str) -> dict:
    """
    URL 파라미터로 받은 order_id와 user_id로 주문 상세를 반환한다.

    [위반 §4-2] cursor.execute() 오용
      - f-string으로 SQL 문자열을 직접 조합
      - cursor.execute(sql, [params]) 형태가 아닌 params 분리 없는 실행
    [위반 §4-6] 입력값 검증 부재
      - order_id가 숫자인지 isdigit() 검증 없이 쿼리에 삽입
      - IDOR: user_id 소유권 검증도 SQL 레벨에서만 의존
    """
    with connection.cursor() as cursor:
        # ❌ f-string으로 SQL 조합 — 파라미터 바인딩 없음
        sql = (
            f"SELECT o.id, o.status, o.total_price, o.created_at, "
            f"       u.username, u.email "
            f"FROM shop_order o "
            f"JOIN shop_customer u ON o.customer_id = u.id "
            f"WHERE o.id = {order_id} AND o.customer_id = {user_id}"
        )
        cursor.execute(sql)  # ❌ params 인자 없음
        row = cursor.fetchone()

    if not row:
        return {"error": "주문을 찾을 수 없습니다."}

    return {
        "order_id": row[0],
        "status": row[1],
        "total_price": str(row[2]),
        "created_at": str(row[3]),
        "customer": row[4],
        "email": row[5],
    }


def get_orders_by_status(user_id: str, status: str) -> list:
    """
    특정 상태의 주문 목록을 반환한다.

    [위반 §4-2] cursor.execute() 오용
      - % 포매팅으로 SQL 문자열 조합
      - Django 공식 문서 금지 패턴: '%s' 따옴표 감싸기
    [위반 §4-6] 입력값 검증 부재
      - status 값이 허용 목록(paid/pending/shipped/cancelled)인지 확인 없음
    """
    with connection.cursor() as cursor:
        # ❌ %s에 따옴표 + % 포매팅으로 SQL 조합 — 공식 문서 명시 금지 패턴
        sql = (
            "SELECT id, status, total_price, created_at "
            "FROM shop_order "
            "WHERE customer_id = %s AND status = '%s'" % (user_id, status)
        )
        cursor.execute(sql)  # ❌ params 분리 없이 직접 실행
        rows = cursor.fetchall()

    return [
        {
            "order_id": r[0],
            "status": r[1],
            "total_price": str(r[2]),
            "created_at": str(r[3]),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# 2. 상품 검색
# ---------------------------------------------------------------------------

def search_products(keyword: str, category_id: str) -> list:
    """
    키워드와 카테고리로 상품을 검색한다.

    [위반 §4-1] raw() 오용
      - 사용자 입력(keyword)을 f-string으로 raw() 쿼리에 직접 삽입
      - Django 공식 문서: "Do not use string formatting on raw queries"
      - params 인자([f'%{keyword}%']) 없이 직접 LIKE 절에 삽입
    """
    # ❌ f-string으로 raw() 쿼리 직접 조합 — params 인자 없음
    queryset = Product.objects.raw(
        f"SELECT id, name, price, stock, description "
        f"FROM shop_product "
        f"WHERE (name LIKE '%{keyword}%' OR description LIKE '%{keyword}%') "
        f"AND category_id = {category_id} "
        f"AND is_active = 1 "
        f"ORDER BY created_at DESC"
    )

    return [
        {
            "id": p.id,
            "name": p.name,
            "price": str(p.price),
            "stock": p.stock,
        }
        for p in queryset
    ]


def search_products_by_price_range(min_price: str, max_price: str) -> list:
    """
    가격 범위로 상품을 검색한다.

    [위반 §4-3] extra() / RawSQL 오용
      - min_price, max_price를 extra()의 where 절에 직접 삽입
      - Django 공식 문서: extra() 사용 시 각별한 주의 필요 (exercise caution)
      - params 인자 없이 f-string으로 where 절 직접 조합
    """
    # ❌ extra()에 사용자 입력을 직접 삽입 — params 인자 없음
    queryset = Product.objects.extra(
        where=[f"price >= {min_price} AND price <= {max_price}"]  # ❌
    ).filter(stock__gt=0).values("id", "name", "price", "category_id")

    return list(queryset)


# ---------------------------------------------------------------------------
# 3. 상품 목록 정렬
# ---------------------------------------------------------------------------

def list_products_sorted(sort_by: str, direction: str, category_id: int) -> list:
    """
    상품 목록을 정렬하여 반환한다.
    sort_by와 direction을 쿼리 파라미터로 받는다.

    [위반 §4-4] ORDER BY 동적 정렬
      - ORDER BY 절에 sort_by, direction을 Allowlist 검증 없이 직접 삽입
      - 컬럼명은 parameterized query로 보호 불가 — Allowlist만이 해결책
      - 공격자가 subquery나 임의 SQL 구문을 direction 자리에 삽입 가능
    """
    with connection.cursor() as cursor:
        # ❌ ORDER BY에 사용자 입력 직접 삽입 — Allowlist 검증 없음
        sql = (
            f"SELECT id, name, price, stock "
            f"FROM shop_product "
            f"WHERE category_id = %s AND stock > 0 "
            f"ORDER BY {sort_by} {direction}"  # ❌ 임의 컬럼명·방향 삽입 가능
        )
        cursor.execute(sql, [category_id])
        rows = cursor.fetchall()

    return [
        {"id": r[0], "name": r[1], "price": str(r[2]), "stock": r[3]}
        for r in rows
    ]


def list_all_products_sorted(sort_by: str, direction: str) -> list:
    """
    전체 상품을 정렬하여 반환하는 관리자용 함수.

    [위반 §4-4] ORDER BY 동적 정렬
      - raw()에서도 ORDER BY에 사용자 입력을 직접 삽입
      - UI 드롭다운 선택값이라 안전하다고 오해하는 전형적인 케이스
    """
    # ❌ raw() ORDER BY에도 Allowlist 없이 직접 삽입
    queryset = Product.objects.raw(
        "SELECT id, name, price, stock "
        "FROM shop_product "
        f"ORDER BY {sort_by} {direction}"  # ❌
    )
    return [{"id": p.id, "name": p.name, "price": str(p.price)} for p in queryset]


# ---------------------------------------------------------------------------
# 4. 로그인 처리
# ---------------------------------------------------------------------------

def authenticate_customer(email: str, password: str) -> dict | None:
    """
    이메일과 비밀번호로 Customer를 인증한다.

    [위반 §4-5] 로그인 인증 쿼리
      - 이메일과 비밀번호를 SQL 문자열에 직접 연결
      - email에 ' OR '1'='1 삽입 시 인증 로직 완전 우회 가능
    [위반 §4-2] cursor.execute() 오용
      - % 포매팅으로 SQL 조합, params 인자 없음
    """
    with connection.cursor() as cursor:
        # ❌ 이메일·비밀번호를 SQL 문자열에 직접 연결 — 인증 우회 취약
        sql = (
            "SELECT id, username, email "
            "FROM shop_customer "
            "WHERE email = '%s' AND password = '%s'" % (email, password)  # ❌
        )
        cursor.execute(sql)  # ❌ params 분리 없음
        row = cursor.fetchone()

    if not row:
        return None

    return {"customer_id": row[0], "username": row[1], "email": row[2]}


def login_view(request) -> JsonResponse:
    """
    로그인 API 뷰.

    [위반 §4-5] 로그인 인증 쿼리
      - authenticate_customer()가 SQL Injection에 취약한 함수를 그대로 호출
    [위반 §4-6] 입력값 검증 부재
      - email 형식, password 최소 길이 등 Django Form/Serializer 검증 없음
      - 입력값을 그대로 SQL 실행 함수로 전달
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST 요청만 허용됩니다."}, status=405)

    email = request.POST.get("email", "")
    password = request.POST.get("password", "")

    # ❌ 입력값 형식 검증 없이 바로 SQL 실행 함수로 전달
    customer = authenticate_customer(email, password)

    if customer is None:
        return JsonResponse(
            {"error": "이메일 또는 비밀번호가 올바르지 않습니다."}, status=401
        )

    request.session["customer_id"] = customer["customer_id"]
    request.session["username"] = customer["username"]

    return JsonResponse({"message": "로그인 성공", "username": customer["username"]})
