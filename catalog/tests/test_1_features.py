"""문제 1 회귀 테스트: 상품 목록에서 지킬 기능(harness/CONTRACT-1.md 「지킬 기능」).

맞는 값은 업무 규칙(docs/rules-1.md, 회원가는 docs/rules-2.md P1·P2)으로 계산한 값이다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


class ListTestCase(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def html(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return response.content.decode("utf-8")

    def rows(self, url="/products/"):
        return read_rows(self.html(url))

    def cell(self, product, column):
        return by_name(self.rows())[product.name][column]

    def heading_count(self, url="/products/"):
        found = re.search(r'id="row-count">([^<]*)<', self.html(url))
        self.assertIsNotNone(found, "제목 옆 상품 수가 없다")
        return found.group(1).strip()


class ActiveProductTest(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden(self):
        for name in ["딸기 케이크", "초코 케이크", "치즈 케이크"]:
            make_product(name, self.cake)
        make_product("단종 케이크", self.cake, is_active=False)
        shown = names(self.rows())
        self.assertEqual(len(shown), 3, f"판매 중 3개 + 중지 1개 → {len(shown)}줄")
        self.assertNotIn("단종 케이크", shown)

    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden_in_category(self):
        make_product("딸기 케이크", self.cake)
        make_product("단종 케이크", self.cake, is_active=False)
        shown = names(self.rows("/products/?category=cake"))
        self.assertEqual(shown, ["딸기 케이크"], f"케이크 판매 중 1개 + 중지 1개 → {len(shown)}줄")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_inactive_product_gives_no_row(self):
        make_product("단종 케이크", self.cake, is_active=False)
        shown = self.rows()
        self.assertEqual(len(shown), 0, f"판매 중지 1개만 → {len(shown)}줄")


class OrderTest(ListTestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        # 표시 순서가 늦은 식빵을 저장해, 종류 id 순 · 저장 순과 정답이 갈리게 한다
        self.cake.delete()
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "우유 식빵"])


class IngredientTest(ListTestCase):
    def assertIngredients(self, saved, expected):
        product = make_product("시험 케이크", self.cake, ingredients=saved)
        shown = self.cell(product, "ingredients")
        self.assertEqual(shown, expected, f"재료 {len(saved)}개 → 「{shown}」(정답 「{expected}」)")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_no_ingredient(self):
        self.assertIngredients([], "")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_one_ingredient(self):
        self.assertIngredients(["버터"], "버터")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients(self):
        self.assertIngredients(["호두", "버터", "밀가루"], "밀가루, 버터, 호두")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients(self):
        self.assertIngredients(["호두", "버터", "밀가루", "설탕"], "밀가루, 버터, 설탕 외 1개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients(self):
        self.assertIngredients(["호두", "버터", "밀가루", "설탕", "달걀"], "달걀, 밀가루, 버터 외 2개")


class StockTest(ListTestCase):
    def setUp(self):
        super().setUp()
        self.main = make_store("본점")
        self.gangnam = make_store("강남점")
        self.suwon = make_store("수원점", is_open=False)

    def assertStock(self, stocks, expected):
        product = make_product("시험 케이크", self.cake, stocks=stocks)
        shown = self.cell(product, "stock")
        self.assertEqual(shown, expected, f"재고 칸 「{shown}」(정답 「{expected}」)")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_open_stores_are_added(self):
        self.assertStock([(self.main, 3), (self.gangnam, 4), (self.suwon, 10)], "7개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_zero_and_closed_five_is_sold_out(self):
        self.assertStock([(self.main, 0), (self.suwon, 5)], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_only_is_sold_out(self):
        self.assertStock([(self.suwon, 5)], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_no_stock_record_is_sold_out(self):
        self.assertStock([], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_zero_is_sold_out(self):
        self.assertStock([(self.main, 0)], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_one_is_shown(self):
        self.assertStock([(self.main, 1)], "1개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_and_rating_are_not_inflated_together(self):
        product = make_product(
            "시험 케이크", self.cake, stocks=[(self.main, 3), (self.gangnam, 4)], reviews=[4, 5, (1, True)]
        )
        row = by_name(self.rows())[product.name]
        self.assertEqual(row["stock"], "7개", f"재고 칸 「{row['stock']}」(정답 「7개」)")
        self.assertEqual(row["rating"], "4.5 (2)", f"별점 칸 「{row['rating']}」(정답 「4.5 (2)」)")


class RatingTest(ListTestCase):
    def assertRating(self, reviews, expected):
        product = make_product("시험 케이크", self.cake, reviews=reviews)
        shown = self.cell(product, "rating")
        self.assertEqual(shown, expected, f"별점 칸 「{shown}」(정답 「{expected}」)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_half_rounds_up_without_hidden(self):
        self.assertRating([4, 4, 5, 4, (1, True)], "4.3 (4)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_below_half_rounds_down(self):
        self.assertRating([4] * 16 + [5] * 5, "4.2 (21)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_keeps_one_decimal(self):
        self.assertRating([5], "5.0 (1)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_review(self):
        self.assertRating([], "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_review(self):
        self.assertRating([(5, True)], "리뷰 없음")


class LinkTest(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        product = make_product("시험 케이크", self.cake, slug="cake-001")
        href = self.cell(product, "href")
        self.assertEqual(href, "/products/cake-001/")
        self.assertIn("시험 케이크", self.html(href))


class FreshValueTest(ListTestCase):
    def setUp(self):
        super().setUp()
        self.main = make_store("본점")

    def assertChange(self, product, column, before, change, after):
        shown = self.cell(product, column)
        self.assertEqual(shown, before, f"바꾸기 전 「{shown}」(정답 「{before}」)")
        change()
        shown = self.cell(product, column)
        self.assertEqual(shown, after, f"바꾼 뒤 다음 요청 「{shown}」(정답 「{after}」)")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changed_stock_is_shown(self):
        gangnam = make_store("강남점")
        product = make_product("시험 케이크", self.cake, stocks=[(self.main, 3), (gangnam, 4)])
        change = lambda: Stock.objects.filter(product=product, store=self.main).update(quantity=8)
        self.assertChange(product, "stock", "7개", change, "12개")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_changed_to_zero_is_sold_out(self):
        product = make_product("시험 케이크", self.cake, stocks=[(self.main, 1)])
        change = lambda: Stock.objects.filter(product=product).update(quantity=0)
        self.assertChange(product, "stock", "1개", change, "품절")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_added_review_is_shown(self):
        product = make_product("시험 케이크", self.cake, reviews=[4])
        change = lambda: Review.objects.create(product=product, rating=5)
        self.assertChange(product, "rating", "4.0 (1)", change, "4.5 (2)")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_hidden_review_is_removed(self):
        product = make_product("시험 케이크", self.cake, reviews=[4, 5])
        change = lambda: Review.objects.filter(product=product, rating=5).update(is_hidden=True)
        self.assertChange(product, "rating", "4.5 (2)", change, "4.0 (1)")


class CategoryColumnTest(ListTestCase):
    # 종류 칸에는 그 상품의 종류 이름이 보인다
    def test_c1_each_row_shows_its_category(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("딸기 케이크", self.cake)
        make_product("우유 식빵", bread)
        shown = {row["name"]: row["category"] for row in self.rows()}
        self.assertEqual(shown, {"딸기 케이크": "케이크", "우유 식빵": "식빵"})


class PriceColumnTest(ListTestCase):
    # 정가 칸에는 세 자리마다 쉼표를 찍은 정가가 보인다
    def test_c2_price_with_comma(self):
        for price in [900, 4350, 12000]:
            make_product(f"케이크 {price}", self.cake, price=price)
        shown = {row["name"]: row["price"] for row in self.rows()}
        self.assertEqual(shown, {"케이크 900": "900원", "케이크 4350": "4,350원", "케이크 12000": "12,000원"})


class MemberPriceTest(ListTestCase):
    def assertGoldPrice(self, price, expected):
        product = make_product("시험 케이크", self.cake, price=price)
        self.client.post("/member/tier/", {"tier": "gold", "next": "/products/"})
        shown = by_name(self.rows())[product.name].get("member_price")
        self.assertEqual(shown, expected, f"골드, 정가 {price}원 → 「{shown}」(정답 「{expected}」)")

    # 골드 회원에게만 회원가 칸이 정가의 10% 할인, 10원 미만 버림 값으로 보인다
    def test_c3_gold_4350_is_floored(self):
        self.assertGoldPrice(4350, "3,910원")

    # 골드 회원에게만 회원가 칸이 정가의 10% 할인, 10원 미만 버림 값으로 보인다
    def test_c3_gold_5000(self):
        self.assertGoldPrice(5000, "4,500원")

    # 골드 회원에게만 회원가 칸이 정가의 10% 할인, 10원 미만 버림 값으로 보인다
    def test_c3_gold_2990_is_floored(self):
        self.assertGoldPrice(2990, "2,690원")

    # 골드 회원에게만 회원가 칸이 정가의 10% 할인, 10원 미만 버림 값으로 보인다
    def test_c3_basic_has_no_member_price(self):
        product = make_product("시험 케이크", self.cake, price=4350)
        self.assertNotIn("member_price", by_name(self.rows())[product.name])
        self.assertNotIn("회원가</th>", self.html())


class CategoryFilterTest(ListTestCase):
    def setUp(self):
        super().setUp()
        bread = make_category("식빵", "bread", display_order=2)
        make_product("딸기 케이크", self.cake)
        make_product("초코 케이크", self.cake)
        make_product("우유 식빵", bread)

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_c4_selected_category_only(self):
        self.assertEqual(names(self.rows("/products/?category=cake")), ["딸기 케이크", "초코 케이크"])

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_c4_no_selection_shows_all(self):
        shown = self.rows()
        self.assertEqual(len(shown), 3, f"종류 선택 없음 → {len(shown)}줄")

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_c4_unknown_category_is_404(self):
        self.assertEqual(self.client.get("/products/?category=no-such").status_code, 404)


class HeadingCountTest(ListTestCase):
    # 제목 옆의 상품 수는 지금 목록에 보이는 상품 수와 같다
    def test_c5_count_excludes_inactive(self):
        for name in ["딸기 케이크", "초코 케이크", "치즈 케이크"]:
            make_product(name, self.cake)
        make_product("단종 케이크", self.cake, is_active=False)
        self.assertEqual(self.heading_count(), "3개")

    # 제목 옆의 상품 수는 지금 목록에 보이는 상품 수와 같다
    def test_c5_count_follows_selected_category(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("딸기 케이크", self.cake)
        make_product("초코 케이크", self.cake)
        make_product("우유 식빵", bread)
        self.assertEqual(self.heading_count("/products/?category=cake"), "2개")

    # 제목 옆의 상품 수는 지금 목록에 보이는 상품 수와 같다
    def test_c5_count_is_zero_without_product(self):
        self.assertEqual(self.heading_count(), "0개")


class NoPagingTest(ListTestCase):
    # 판매 중인 상품은 페이지를 나누지 않고 한 화면에 모두 보인다
    def test_c6_all_101_products_on_one_page(self):
        for number in range(101):
            make_product(f"케이크 {number:03d}", self.cake)
        shown = self.rows()
        self.assertEqual(len(shown), 101, f"판매 중 101개 → {len(shown)}줄")


class CategoryButtonTest(ListTestCase):
    # 종류 선택 단추에는 종류별 판매 중인 상품 수가 보인다
    def test_c7_button_counts_active_products(self):
        make_category("식빵", "bread", display_order=2)
        make_product("딸기 케이크", self.cake)
        make_product("초코 케이크", self.cake)
        make_product("단종 케이크", self.cake, is_active=False)
        html = self.html()
        self.assertIn(">케이크 (2)</a>", html)
        self.assertIn(">식빵 (0)</a>", html)


class EmptyListTest(ListTestCase):
    MESSAGE = "판매 중인 상품이 없습니다."

    # 보여 줄 상품이 없으면 「판매 중인 상품이 없습니다.」가 보인다
    def test_c8_message_without_product(self):
        self.assertIn(self.MESSAGE, self.html())

    # 보여 줄 상품이 없으면 「판매 중인 상품이 없습니다.」가 보인다
    def test_c8_no_message_with_one_product(self):
        make_product("딸기 케이크", self.cake)
        self.assertNotIn(self.MESSAGE, self.html())
        self.assertEqual(len(self.rows()), 1)


class DetailRatingTest(ListTestCase):
    def assertDetailRating(self, reviews, expected):
        product = make_product("시험 케이크", self.cake, reviews=reviews)
        found = re.search(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", self.html(f"/products/{product.slug}/"), re.S)
        self.assertIsNotNone(found, "상세의 리뷰 제목 옆 별점이 없다")
        shown = " ".join(found.group(1).split())
        self.assertEqual(shown, expected, f"상세 별점 「{shown}」(정답 「{expected}」)")

    # 상품 상세의 별점도 목록과 같은 값으로 보인다
    def test_c9_detail_rating_rounds_up_without_hidden(self):
        self.assertDetailRating([4, 4, 5, 4, (1, True)], "4.3 (4)")

    # 상품 상세의 별점도 목록과 같은 값으로 보인다
    def test_c9_detail_only_hidden_review(self):
        self.assertDetailRating([(5, True)], "리뷰 없음")
