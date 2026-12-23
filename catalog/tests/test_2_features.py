"""문제 2 회귀 테스트: 회원가에서 지킬 기능(harness/CONTRACT-2.md 「지킬 기능」).

데이터는 notes/keep-2.md의 정답 데이터셋이고, 맞는 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다.
골드 등급의 장바구니 금액은 여기서 보지 않는다(지금 틀리는 값이라 재현 테스트 C1이 맡는다).
"""

from django.test import TestCase
from django.urls import reverse

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

EVERY_PRICE = ("list", "detail", "cart_unit", "cart_line", "cart_total", "order_unit", "order_total")
NOT_CART = ("list", "detail", "order_unit")


def product_of(price):
    return make_product(f"빵 {price}", make_category(), price=price)


def order_cart(client, items):
    """장바구니를 비우고 [(상품, 수량)]을 담아 주문한다 → (장바구니 화면, 주문 완료 화면)."""
    client.post("/cart/clear/")
    for product, quantity in items:
        client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
    cart = client.get("/cart/").content.decode("utf-8")
    return cart, client.post("/order/", follow=True).content.decode("utf-8")


def amounts(page, total_id):
    """장바구니 · 주문 완료 화면 → ([줄 금액], 합계)."""
    return [row["line_total"] for row in _rows(page, "data-line")], _text(page, total_id)


def banners(client, *urls):
    return {url: _text(client.get(url).content.decode("utf-8"), "member-banner") for url in urls}


class BasicPriceTest(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        for price, tier, keys, won in [
            (4350, "basic", EVERY_PRICE, "4,350원"),
            (4350, "gold", NOT_CART, "3,910원"),
            (5000, "basic", EVERY_PRICE, "5,000원"),
            (4355, "basic", EVERY_PRICE, "4,355원"),
        ]:
            with self.subTest(price=price, tier=tier):
                product = product_of(price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=1, tier=tier)  # When
                self.assertEqual({key: seen[key] for key in keys}, dict.fromkeys(keys, won))  # Then


class GoldPriceTest(TestCase):
    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_is_floored(self):
        for price, won in [(4350, "3,910원"), (2990, "2,690원"), (5000, "4,500원")]:
            with self.subTest(price=price):
                product = product_of(price)  # Given
                seen = screen_prices(self.client, product.slug, tier="gold")  # When
                self.assertEqual({key: seen[key] for key in NOT_CART}, dict.fromkeys(NOT_CART, won))  # Then


class LineTotalTest(TestCase):
    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_and_total(self):
        for tier, items, lines, total in [
            ("gold", [(4350, 2)], ["7,820원"], "7,820원"),
            ("gold", [(5000, 2)], ["9,000원"], "9,000원"),
            ("gold", [(4350, 2), (5000, 1)], ["7,820원", "4,500원"], "12,320원"),
            ("basic", [(4355, 2), (5000, 1)], ["8,710원", "5,000원"], "13,710원"),
        ]:
            with self.subTest(tier=tier, items=items):
                chosen = [(product_of(price), quantity) for price, quantity in items]  # Given
                set_tier(self.client, tier)
                cart, done = order_cart(self.client, chosen)  # When
                self.assertEqual(amounts(done, "order-total"), (lines, total))  # Then
                if tier == "basic":
                    self.assertEqual(amounts(cart, "cart-total"), (lines, total))


class BannerRateTest(TestCase):
    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate(self):
        for tier, text in [("gold", "골드 회원 10% 할인")]:
            with self.subTest(tier=tier):
                urls = ["/", "/products/", f"/products/{product_of(4350).slug}/", "/cart/", reverse("reservations:new")]  # Given
                set_tier(self.client, tier)
                seen = banners(self.client, *urls)  # When
                self.assertEqual(seen, dict.fromkeys(urls, text))  # Then


class SavedOrderTest(TestCase):
    # 기능: 주문하면 그때의 등급과 화면에 보인 단가 · 금액이 그대로 저장된다 (C2) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_c2_order_is_saved(self):
        for tier, price, quantity, unit, total in [
            ("gold", 4350, 2, 3910, 7820),
            ("gold", 5000, 1, 4500, 4500),
            ("basic", 4355, 2, 4355, 8710),
        ]:
            with self.subTest(tier=tier, price=price):
                product, before = product_of(price), Order.objects.count()  # Given
                set_tier(self.client, tier)
                order_cart(self.client, [(product, quantity)])  # When
                self.assertEqual(Order.objects.count(), before + 1)  # Then
                order = Order.objects.latest("id")
                self.assertEqual((order.tier, order.total), (tier, total))
                self.assertEqual(list(order.lines.values_list("unit_price", "quantity", "line_total")), [(unit, quantity, total)])


class NoBannerTest(TestCase):
    # 기능: 일반 등급에는 골드 배너가 보이지 않는다 (C3) · F-PRICING-010 · T-PRICING-010-FUNC-001
    def test_c3_basic_has_no_banner(self):
        for tier in [None, "basic"]:
            with self.subTest(tier=tier):
                client = self.client_class()  # Given
                urls = ["/", "/products/", f"/products/{product_of(4350).slug}/", "/cart/", reverse("reservations:new")]
                if tier:
                    set_tier(client, tier)
                seen = banners(client, *urls)  # When
                self.assertEqual(seen, dict.fromkeys(urls, ""))  # Then


class TierSwitchTest(TestCase):
    # 기능: 머리글에서 회원 등급을 바꾸면 화면의 금액과 배너가 따라 바뀐다 (C4) · F-PRICING-011 · T-PRICING-011-FUNC-001
    def test_c4_tier_switch(self):
        for price, old, new, shown in [
            (4350, "basic", "gold", ("4,350원", "3,910원", "골드 회원 10% 할인")),
            (4350, "gold", "basic", ("4,350원", "", "")),
            (5000, "basic", "gold", ("5,000원", "4,500원", "골드 회원 10% 할인")),
        ]:
            with self.subTest(price=price, new=new):
                url = f"/products/{product_of(price).slug}/"  # Given
                set_tier(self.client, old)
                self.client.get(url)
                set_tier(self.client, new)  # When
                page = self.client.get(url).content.decode("utf-8")
                self.assertEqual(tuple(_text(page, i) for i in ("list-price", "member-price", "member-banner")), shown)  # Then
