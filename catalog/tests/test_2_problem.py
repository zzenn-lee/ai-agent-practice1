"""문제 2 재현 테스트: 골드 회원 금액이 화면마다 다르다. 고치기 전에는 실패가 정상이다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def walnut(self):
        return make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail(self):
        product = self.walnut()  # Given
        seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")  # When
        shown = {key: seen[key] for key in ("detail", "cart_unit", "cart_total", "order_total")}  # Then
        self.assertEqual(shown, {"detail": "3,910원", "cart_unit": "3,910원", "cart_total": "7,820원", "order_total": "7,820원"})

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_setting(self):
        product = self.walnut()  # Given
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, product.slug, quantity=2, tier="gold"))  # When
        missed = {name: value for name, (ok, value) in report.items() if not ok}  # Then
        self.assertEqual(missed, {}, f"설정을 따르지 않는 화면 {len(missed)}곳: {missed}")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place(self):
        expected = (1, 0)  # Given
        found = source_report()  # When
        counts = (len(found["setting_reads"]), len(found["literals"]))  # Then
        self.assertEqual(counts, expected, f"설정 참조 {counts[0]}곳 · 하드코딩 {counts[1]}곳: {found}")
