# shop/checkout_views.py
#
# 결제 / 주문 완료 / 계정 설정 / 포인트 사용 뷰
# Django E-Commerce 백엔드 — 결제 흐름 뷰 레이어
#
# [데모] Clickjacking 위반 패턴 포함 파일
# 각 위반 패턴은 참조 문서(Clickjacking_Django_Ecommerce.docx)의 섹션 번호로 표시
#
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# [위반 §4-1] XFrameOptionsMiddleware 미설정
#
# 아래 settings.py 블록에서 XFrameOptionsMiddleware가 누락되어 있음.
# 실제 프로젝트에서는 ecommerce/settings.py에 반영됨.
#
# MIDDLEWARE = [
#     'django.middleware.security.SecurityMiddleware',
#     'django.contrib.sessions.middleware.SessionMiddleware',
#     'django.middleware.common.CommonMiddleware',
#     'django.middleware.csrf.CsrfViewMiddleware',
#     'django.contrib.auth.middleware.AuthenticationMiddleware',
#     'django.contrib.messages.middleware.MessageMiddleware',
#     # ❌ 'django.middleware.clickjacking.XFrameOptionsMiddleware' 누락
# ]
#
# [위반 §4-4] CSRF + Session Cookie SameSite 설정 누락
#
# SESSION_COOKIE_SAMESITE = 'Lax'   # ❌ 설정 없음
# CSRF_COOKIE_SAMESITE = 'Strict'   # ❌ 설정 없음
# SESSION_COOKIE_SECURE = True       # ❌ 설정 없음
# CSRF_COOKIE_SECURE = True          # ❌ 설정 없음
# SESSION_COOKIE_HTTPONLY = True     # ❌ 설정 없음
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.clickjacking import xframe_options_exempt

from shop.models import Customer, Product


# ---------------------------------------------------------------------------
# 1. 결제 / 주문 완료 뷰
# ---------------------------------------------------------------------------

# [위반 §4-2] xframe_options_exempt 잘못 적용
# 결제 뷰에 exempt 적용 — 공격자가 투명 iframe으로 덮어 의도치 않은 결제 유도 가능
# Django 공식 문서: exempt는 외부 공개 위젯에만 사용
@xframe_options_exempt  # ❌ 결제 뷰에 절대 적용하면 안 됨
def checkout_view(request):
    """
    결제 페이지 뷰.
    장바구니 상품을 확인하고 결제를 진행한다.

    [위반 §4-2] xframe_options_exempt 잘못 적용
      - 이 뷰는 외부 iframe에 삽입될 수 있어 Clickjacking 공격에 노출
      - 공격자가 '결제하기' 버튼 위에 투명 iframe을 올려 사용자가 모르게 클릭하게 유도
    """
    if request.method == "GET":
        customer_id = request.session.get("customer_id")
        if not customer_id:
            return redirect("/login/")

        try:
            from shop.models import CartItem  # type: ignore[attr-defined]
            cart_items = CartItem.objects.filter(
                cart__customer_id=customer_id
            ).select_related("product")
        except Exception:
            cart_items = []

        total = sum(item.product.price * item.quantity for item in cart_items)
        return render(request, "shop/checkout.html", {
            "cart_items": cart_items,
            "total": total,
        })

    if request.method == "POST":
        customer_id = request.session.get("customer_id")
        if not customer_id:
            return JsonResponse({"error": "로그인이 필요합니다."}, status=401)

        payment_method = request.POST.get("payment_method", "card")
        shipping_address = request.POST.get("shipping_address", "")

        # 결제 처리 로직 (생략)
        return JsonResponse({"message": "결제가 완료되었습니다.", "order_id": 9999})

    return HttpResponse(status=405)


# [위반 §4-2] xframe_options_exempt 잘못 적용
# 주문 완료 뷰에 exempt 적용 — 주문 확정 버튼 Clickjacking 공격 가능
@xframe_options_exempt  # ❌ 주문 완료 뷰에도 절대 적용하면 안 됨
def order_confirm_view(request, order_id: int):
    """
    주문 확정 뷰.
    결제 완료 후 주문을 최종 확정한다.

    [위반 §4-2] xframe_options_exempt 잘못 적용
      - 주문 확정 버튼이 iframe 안에 노출되어
        공격자가 사용자 모르게 임의 상품 주문을 확정시킬 수 있음
    """
    customer_id = request.session.get("customer_id")
    if not customer_id:
        return redirect("/login/")

    if request.method == "POST":
        # 주문 확정 처리 (생략)
        return JsonResponse({
            "message": "주문이 확정되었습니다.",
            "order_id": order_id,
            "status": "confirmed",
        })

    return render(request, "shop/order_confirm.html", {"order_id": order_id})


# ---------------------------------------------------------------------------
# 2. 계정 정보 변경 뷰
# ---------------------------------------------------------------------------

# [위반 §4-2] xframe_options_exempt 잘못 적용
# 계정 설정 뷰에 exempt 적용 — 비밀번호·배송지 무단 변경 유도 가능
@xframe_options_exempt  # ❌ 인증이 필요한 계정 변경 뷰에 절대 사용하면 안 됨
def account_settings_view(request):
    """
    계정 정보 변경 뷰 (이메일, 비밀번호, 기본 배송지).

    [위반 §4-2] xframe_options_exempt 잘못 적용
      - 이 뷰가 외부 iframe에 노출되면 공격자가
        사용자 모르게 이메일, 비밀번호, 배송지를 변경할 수 있음
      - E-Commerce에서 가장 심각한 계정 탈취 경로 중 하나
    """
    customer_id = request.session.get("customer_id")
    if not customer_id:
        return redirect("/login/")

    customer = get_object_or_404(Customer, id=customer_id)

    if request.method == "POST":
        new_email = request.POST.get("email", customer.email)
        new_username = request.POST.get("username", customer.username)

        customer.email = new_email
        customer.username = new_username
        customer.save()

        return JsonResponse({"message": "계정 정보가 업데이트되었습니다."})

    return render(request, "shop/account_settings.html", {"customer": customer})


def change_password_view(request):
    """
    비밀번호 변경 뷰.

    [위반 §4-1] XFrameOptionsMiddleware 미설정으로 인한 전체 노출
      - 미들웨어 자체가 없으므로 이 뷰에도 X-Frame-Options 헤더가 없음
      - 명시적 데코레이터가 없어도 기본 DENY가 동작하지 않음
    [위반 §4-4] CSRF + Session Cookie SameSite 설정 누락
      - SameSite 미설정으로 크로스 사이트 요청에 세션 쿠키가 포함될 수 있음
      - Clickjacking과 CSRF가 결합되어 피해 범위 확대
    """
    customer_id = request.session.get("customer_id")
    if not customer_id:
        return redirect("/login/")

    if request.method == "POST":
        current_password = request.POST.get("current_password", "")
        new_password = request.POST.get("new_password", "")

        customer = get_object_or_404(Customer, id=customer_id)

        if customer.password != current_password:
            return JsonResponse({"error": "현재 비밀번호가 올바르지 않습니다."}, status=400)

        customer.password = new_password
        customer.save()

        return JsonResponse({"message": "비밀번호가 변경되었습니다."})

    return render(request, "shop/change_password.html")


# ---------------------------------------------------------------------------
# 3. 포인트 / 쿠폰 사용 뷰
# ---------------------------------------------------------------------------

# [위반 §4-2] xframe_options_exempt 잘못 적용
# 포인트 사용 뷰에 exempt 적용 — 사용자 포인트 무단 소진 공격 가능
@xframe_options_exempt  # ❌ 포인트 사용 뷰에도 절대 적용하면 안 됨
def use_points_view(request):
    """
    포인트 사용 뷰.
    결제 시 적립 포인트를 차감하여 할인에 사용한다.

    [위반 §4-2] xframe_options_exempt 잘못 적용
      - 포인트 사용 버튼이 iframe에 노출되면 공격자가
        사용자 적립 포인트를 강제로 소진시킬 수 있음
      - 금전적 피해와 직결
    """
    customer_id = request.session.get("customer_id")
    if not customer_id:
        return JsonResponse({"error": "로그인이 필요합니다."}, status=401)

    if request.method != "POST":
        return HttpResponse(status=405)

    points_to_use = request.POST.get("points", 0)
    order_id = request.POST.get("order_id")

    # 포인트 차감 처리 (생략)
    return JsonResponse({
        "message": f"{points_to_use} 포인트가 사용되었습니다.",
        "order_id": order_id,
        "discount": points_to_use,
    })


def apply_coupon_view(request):
    """
    쿠폰 적용 뷰.

    [위반 §4-1] XFrameOptionsMiddleware 미설정으로 인한 전체 노출
      - 미들웨어 누락으로 이 뷰도 외부 iframe에 삽입 가능
    [위반 §4-4] CSRF + Session Cookie SameSite 설정 누락
      - SameSite 미설정 상태에서 iframe 안 폼 제출이 발생하면
        크로스 사이트 쿠폰 무단 사용 가능
    """
    customer_id = request.session.get("customer_id")
    if not customer_id:
        return JsonResponse({"error": "로그인이 필요합니다."}, status=401)

    if request.method != "POST":
        return HttpResponse(status=405)

    coupon_code = request.POST.get("coupon_code", "")
    order_id = request.POST.get("order_id")

    # 쿠폰 유효성 검증 및 할인 적용 (생략)
    valid_coupons = {"SAVE10": 10, "SAVE20": 20, "WELCOME": 5}
    discount = valid_coupons.get(coupon_code.upper(), 0)

    if discount == 0:
        return JsonResponse({"error": "유효하지 않은 쿠폰 코드입니다."}, status=400)

    return JsonResponse({
        "message": f"쿠폰이 적용되었습니다. {discount}% 할인",
        "discount_rate": discount,
        "order_id": order_id,
    })
