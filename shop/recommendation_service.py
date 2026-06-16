# shop/recommendation_service.py
#
# 상품 추천 / 중복 탐지 / 쿠폰 적용 / 가격 범위 탐색 / 랭킹 계산 서비스
# Django E-Commerce 백엔드 — 추천 및 분석 레이어
#
# [데모] Time Complexity 위반 패턴 포함 파일
# 각 위반 패턴은 참조 문서(Time_Complexity_Ecommerce_v2.docx)의 패턴 번호로 표시

from shop.models import Category, Product


# ---------------------------------------------------------------------------
# 1. 상품 추천 — O(N²) 유사도 계산
# ---------------------------------------------------------------------------

def get_similar_products(target_product_id: int, all_products: list) -> list:
    """
    대상 상품과 유사한 상품 Top 5를 반환한다.
    카테고리, 가격대, 재고 여부를 기준으로 유사도 점수를 계산한다.

    [위반 Pattern 1] 이중 반복문 O(N²)
      - 모든 상품 쌍을 이중 루프로 비교
      - 상품 10만 개면 10억 연산 발생
      - dict 사전구성으로 O(N) 개선 가능
    [위반 Pattern 5] 매 API 요청마다 O(N²) 연산 반복
      - 캐싱 없이 매 요청마다 전체 유사도 계산 실행
    """
    target = None
    for p in all_products:
        if p["id"] == target_product_id:
            target = p
            break

    if target is None:
        return []

    scored = []
    # ❌ O(N²): 전체 상품을 이중 루프로 비교 — dict 사전구성 없음
    for product in all_products:
        if product["id"] == target_product_id:
            continue

        score = 0
        # ❌ 이중 루프 내부에서 또 다른 루프로 태그 비교
        for tag in product.get("tags", []):
            for target_tag in target.get("tags", []):
                if tag == target_tag:  # ❌ O(N²): 모든 태그 쌍 비교
                    score += 2

        if product.get("category_id") == target.get("category_id"):
            score += 5

        price_diff = abs(product["price"] - target["price"])
        if price_diff < 10000:
            score += 3
        elif price_diff < 50000:
            score += 1

        scored.append({"product": product, "score": score})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return [s["product"] for s in scored[:5]]


def compute_product_similarity_matrix(products: list) -> dict:
    """
    전체 상품 간 유사도 행렬을 계산한다.
    추천 시스템의 오프라인 학습 단계에서 사용한다.

    [위반 Pattern 1] 이중 반복문 O(N²)
      - N개 상품에 대해 N×N 쌍을 모두 비교
      - 캐싱이나 배치 없이 매 요청마다 전체 행렬 재계산
    [위반 Pattern 5] 매 API 요청마다 고비용 연산 반복
      - Redis 캐싱이나 Celery 배치 없이 실시간 계산
    """
    similarity = {}

    # ❌ O(N²): 전체 상품 쌍을 이중 루프로 비교
    for i, product_a in enumerate(products):
        for j, product_b in enumerate(products):
            if i == j:
                continue

            key = (product_a["id"], product_b["id"])
            score = 0

            if product_a.get("category_id") == product_b.get("category_id"):
                score += 10

            price_ratio = min(product_a["price"], product_b["price"]) / max(
                product_a["price"], product_b["price"], 1
            )
            score += int(price_ratio * 5)

            # ❌ 이중 루프 안에서 또 이중 루프 — O(N² × T²)
            common_tags = 0
            for tag_a in product_a.get("tags", []):
                for tag_b in product_b.get("tags", []):
                    if tag_a == tag_b:
                        common_tags += 1
            score += common_tags * 2

            similarity[key] = score

    return similarity


# ---------------------------------------------------------------------------
# 2. 중복 탐지 — 리스트 선형 탐색 O(N)
# ---------------------------------------------------------------------------

def find_duplicate_orders(order_ids: list[int]) -> list[int]:
    """
    중복 주문 ID를 탐지하여 반환한다.

    [위반 Pattern 2] 리스트 선형 탐색 O(N)
      - 이미 본 ID를 리스트로 관리하여 `in` 연산이 O(N)
      - set으로 변환 시 O(1) 조회 가능
      - 주문 100만 건 처리 시 O(N²) 누적 비용 발생
    """
    seen = []       # ❌ set 대신 list 사용 — in 연산이 O(N)
    duplicates = []

    for order_id in order_ids:
        if order_id in seen:  # ❌ O(N): 리스트 선형 탐색
            duplicates.append(order_id)
        else:
            seen.append(order_id)  # ❌ O(1)이어야 할 삽입도 append로 처리

    return duplicates


def check_valid_coupon(coupon_code: str, active_coupons: list[str]) -> bool:
    """
    쿠폰 코드가 유효한지 확인한다.

    [위반 Pattern 2] 리스트 선형 탐색 O(N)
      - active_coupons를 list로 받아 `in` 연산으로 선형 탐색
      - 쿠폰 100만 개, 초당 1만 요청 → 초당 100억 연산
      - set 변환 한 줄로 O(1) 개선 가능
    """
    # ❌ O(N): 리스트에서 선형 탐색 — set 미사용
    return coupon_code.upper() in active_coupons  # ❌ list의 in → O(N)


def get_eligible_products_for_promotion(
    product_ids: list[int],
    promoted_ids: list[int],
) -> list[int]:
    """
    프로모션 대상 상품 ID만 필터링하여 반환한다.

    [위반 Pattern 1] 이중 반복문 O(N²)
      - product_ids와 promoted_ids를 이중 루프로 비교
      - promoted_ids를 set으로 변환하면 O(N+M)으로 개선 가능
    [위반 Pattern 2] 리스트 선형 탐색 O(N)
      - `pid in promoted_ids` 가 O(N) — set 미사용
    """
    eligible = []

    # ❌ O(N×M): 이중 루프로 교집합 탐색
    for pid in product_ids:
        for promoted_id in promoted_ids:  # ❌ set 교집합 대신 이중 루프
            if pid == promoted_id:
                eligible.append(pid)
                break

    return eligible


# ---------------------------------------------------------------------------
# 3. 가격 범위 탐색 — 정렬된 리스트 선형 순회
# ---------------------------------------------------------------------------

def get_products_in_price_range(
    sorted_prices: list[tuple],
    min_price: int,
    max_price: int,
) -> list[tuple]:
    """
    정렬된 (price, product_id) 리스트에서 가격 범위에 해당하는 상품을 반환한다.

    [위반 Pattern 4] 정렬된 데이터 선형 탐색 O(N)
      - 정렬된 리스트를 처음부터 끝까지 순회
      - bisect 모듈을 사용하면 O(log N)으로 개선 가능
      - 가격 필터 API가 초당 수천 회 호출될 때 병목
    """
    result = []

    # ❌ O(N): 정렬된 리스트를 선형 순회 — bisect 미사용
    for price, product_id in sorted_prices:
        if min_price <= price <= max_price:
            result.append((price, product_id))
        # ❌ 정렬된 데이터인데 max_price 초과 시 early exit 없음
        # bisect_left/right로 범위 인덱스를 O(log N)에 찾을 수 있음

    return result


def find_tier_by_purchase_amount(total_purchase: int) -> str:
    """
    누적 구매 금액으로 고객 등급을 반환한다.
    thresholds = [1_000_000, 3_000_000, 5_000_000, 10_000_000]

    [위반 Pattern 4] 정렬된 데이터 선형 탐색 O(N)
      - 정렬된 임계값 리스트를 처음부터 선형 순회
      - bisect.bisect_right(thresholds, total_purchase)로 O(log N) 가능
    """
    thresholds = [1_000_000, 3_000_000, 5_000_000, 10_000_000]
    tiers = ["Bronze", "Silver", "Gold", "Platinum", "Diamond"]

    # ❌ O(N): 정렬된 임계값 리스트 선형 순회 — bisect 미사용
    tier_index = 0
    for i, threshold in enumerate(thresholds):
        if total_purchase >= threshold:
            tier_index = i + 1  # ❌ 전체 순회 후 마지막 인덱스 설정

    return tiers[tier_index]


# ---------------------------------------------------------------------------
# 4. 랭킹 계산 — O(N²) 정렬 직접 구현 + 매 요청마다 반복
# ---------------------------------------------------------------------------

def rank_products_by_score(products: list[dict]) -> list[dict]:
    """
    상품을 점수 기준으로 내림차순 정렬하여 랭킹을 반환한다.

    [위반 Pattern 3] O(N²) 정렬 직접 구현
      - 버블 정렬로 직접 구현 — O(N²)
      - Python 내장 sorted()의 Timsort O(N log N)으로 바꿀 수 있음
      - 상품 10만 개 기준 버블 정렬: 100억 연산 vs sorted(): 170만 연산
    """
    items = list(products)

    # ❌ O(N²) 버블 정렬 직접 구현 — sorted() 미사용
    n = len(items)
    for i in range(n):
        for j in range(0, n - i - 1):  # ❌ 이중 루프
            if items[j]["score"] < items[j + 1]["score"]:
                items[j], items[j + 1] = items[j + 1], items[j]

    for rank, item in enumerate(items, start=1):
        item["rank"] = rank

    return items


def get_top_selling_products(limit: int = 20) -> list[dict]:
    """
    판매량 기준 인기 상품 Top N을 반환한다.
    매 API 요청마다 전체 집계를 재계산한다.

    [위반 Pattern 5] 매 API 요청마다 고비용 연산 반복
      - 캐싱 없이 매 요청마다 DB 집계 + Python 정렬 실행
      - 초당 1,000 요청 시 매 요청마다 전체 정렬 연산 반복
    [위반 Pattern 3] O(N²) 정렬 직접 구현
      - 선택 정렬로 직접 구현 — O(N²)
    """
    # ❌ 캐싱 없이 매 요청마다 전체 상품 로드 + 정렬
    products = list(
        Product.objects.filter(stock__gt=0).values("id", "name", "price")
    )

    # ❌ 판매량 대신 재고 역수로 임의 점수 산출 (데모용)
    for p in products:
        p["score"] = 1.0 / max(p["price"], 1)

    # ❌ O(N²) 선택 정렬 직접 구현 — sorted() 미사용
    n = len(products)
    for i in range(n):
        max_idx = i
        for j in range(i + 1, n):  # ❌ 이중 루프
            if products[j]["score"] > products[max_idx]["score"]:
                max_idx = j
        products[i], products[max_idx] = products[max_idx], products[i]

    return products[:limit]


def compute_category_ranking(category_id: int) -> list[dict]:
    """
    카테고리 내 상품을 가격·재고 복합 기준으로 정렬하여 랭킹을 반환한다.

    [위반 Pattern 5] 매 API 요청마다 고비용 연산 반복
      - Redis 캐싱 없이 매 요청마다 전체 카테고리 상품 정렬
    [위반 Pattern 3] O(N²) 정렬 직접 구현
      - 삽입 정렬로 직접 구현 — O(N²)
      - Django order_by()를 사용하면 DB 레벨 인덱스 활용 가능
    """
    # ❌ 캐싱 없이 매 요청마다 전체 카테고리 상품 로드
    products = list(
        Product.objects.filter(
            category_id=category_id, stock__gt=0
        ).values("id", "name", "price", "stock")
    )

    # ❌ O(N²) 삽입 정렬 직접 구현 — order_by() 미사용
    for i in range(1, len(products)):
        key = products[i]
        j = i - 1
        while j >= 0 and products[j]["price"] > key["price"]:  # ❌ 이중 반복
            products[j + 1] = products[j]
            j -= 1
        products[j + 1] = key

    for rank, p in enumerate(products, start=1):
        p["rank"] = rank

    return products
