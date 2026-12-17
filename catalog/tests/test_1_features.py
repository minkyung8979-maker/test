"""문제 1 상품 목록 — 지킬 기능(회귀 테스트: 고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-1.md R1~R7)으로 계산해 직접 적었다. 지금 화면 값을 베끼지 않았다.
값은 화면에 보이는 글자(목록 표의 칸, 상품 상세의 리뷰 머리)로만 확인하고, 쿼리 모양이나 함수 이름은 보지 않는다.
테스트 이름의 첫 토막(r1 · c1 · d1 …)이 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST = "/products/"
RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)  # 상품 상세의 리뷰 머리에 보이는 별점


class FeatureTestCase(TestCase):
    def rows(self, url=LIST):
        return read_rows(self.client.get(url).content)

    def detail_rating(self, product):
        found = RATING_HEAD.search(self.client.get(f"/products/{product.slug}/").content.decode("utf-8"))
        return " ".join(found.group(1).split()) if found else None

    def verify(self, cases):
        """cases: [(무엇, 규칙으로 계산한 값, 지금 화면 값)]. 다른 것을 모두 모아 한 줄로 알린다(검사 출력에 나오는 줄)."""
        wrong = [f"{what}: 규칙 {rule} · 지금 {actual}" for what, rule, actual in cases if rule != actual]
        if wrong:
            self.fail(" | ".join(wrong))


class ActiveOnlyTests(FeatureTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_listed(self):
        cake = make_category("케이크", "cake", 1)
        for name in ["가 케이크", "나 케이크", "다 케이크", "라 케이크", "마 케이크"]:
            make_product(name, cake)
        make_product("판매중지 케이크", cake, is_active=False)
        rows = self.rows()
        in_cake = self.rows(f"{LIST}?category=cake")
        self.verify([
            ("전체 목록 줄 수", "5줄", f"{len(rows)}줄"),
            ("전체 목록의 판매 중지 상품", "안 보임", "보임" if "판매중지 케이크" in names(rows) else "안 보임"),
            ("케이크 목록 줄 수", "5줄", f"{len(in_cake)}줄"),
            ("케이크 목록의 판매 중지 상품", "안 보임", "보임" if "판매중지 케이크" in names(in_cake) else "안 보임"),
        ])

    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_hidden_in_category_filter(self):
        cake = make_category("케이크", "cake", 1)
        bread = make_category("식빵", "bread", 2)
        make_product("딸기 케이크", cake)
        make_product("옛날 식빵", bread, is_active=False)  # 이 종류에는 판매 중지 상품뿐이다
        in_bread = self.rows(f"{LIST}?category=bread")
        self.verify([
            ("식빵 목록 줄 수(판매 중지만 있는 종류)", "0줄", f"{len(in_bread)}줄"),
            ("전체 목록 줄 수", "1줄", f"{len(self.rows())}줄"),
        ])


class OrderTests(FeatureTestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        # 식빵(표시 순서 2)을 먼저 만들고, 이름순(식빵 < 케이크)과 표시 순서(케이크 = 1)가 반대가 되게 한다.
        bread = make_category("식빵", "bread", 2)
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        make_product("가래떡 식빵", bread)
        self.verify([
            ("전체 목록 순서", "녹차 롤,호두 롤,가래떡 식빵,우유 식빵", ",".join(names(self.rows()))),
            ("케이크 목록 순서", "녹차 롤,호두 롤", ",".join(names(self.rows(f"{LIST}?category=cake")))),
        ])


class IngredientTests(FeatureTestCase):
    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_all_shown(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료3 롤", cake, ingredients=["호두", "버터", "밀가루"])
        self.verify([("재료 3개", "밀가루, 버터, 호두", by_name(self.rows())["재료3 롤"]["ingredients"])])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_cut_with_count(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료4 롤", cake, ingredients=["호두", "버터", "밀가루", "달걀"])
        self.verify([("재료 4개", "달걀, 밀가루, 버터 외 1개", by_name(self.rows())["재료4 롤"]["ingredients"])])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_sorted_regardless_of_insertion_order(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료5 롤", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])  # 업무 규칙 R3의 예시
        make_product("재료2 롤", cake, ingredients=["호두", "달걀"])  # 넣은 순서와 가나다순이 반대
        rows = by_name(self.rows())
        self.verify([
            ("재료 5개(넣은 순서와 다름)", "달걀, 밀가루, 버터 외 2개", rows["재료5 롤"]["ingredients"]),
            ("재료 2개(넣은 순서와 다름)", "달걀, 호두", rows["재료2 롤"]["ingredients"]),
        ])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_not_mixed_between_products(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료 가", cake, ingredients=["밀가루", "버터"])
        make_product("재료 나", cake, ingredients=["버터", "설탕", "달걀", "호두"])  # 버터는 두 상품이 함께 쓴다
        make_product("재료 다", cake, ingredients=["설탕"])
        rows = by_name(self.rows())
        self.verify([
            ("재료 가", "밀가루, 버터", rows["재료 가"]["ingredients"]),
            ("재료 나", "달걀, 버터, 설탕 외 1개", rows["재료 나"]["ingredients"]),
            ("재료 다", "설탕", rows["재료 다"]["ingredients"]),
        ])


class StockTests(FeatureTestCase):
    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_not_counted(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        # 리뷰가 있는 상품에서도 재고 합계가 부풀려지지 않아야 한다(재고와 리뷰를 함께 읽는 코드의 실수)
        make_product("재고 일곱", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 4, 5])
        make_product("재고 휴업뿐", cake, stocks=[(suwon, 5)])
        rows = by_name(self.rows())
        self.verify([
            ("영업 3 + 4 + 휴업 10", "7개", rows["재고 일곱"]["stock"]),
            ("휴업 매장에만 5개", "품절", rows["재고 휴업뿐"]["stock"]),
        ])

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_is_soldout_one_is_shown(self):
        cake = make_category("케이크", "cake", 1)
        main = make_store("본점")
        make_product("재고 영", cake, stocks=[(main, 0)])
        make_product("재고 하나", cake, stocks=[(main, 1)])
        make_product("재고 행 없음", cake)
        rows = by_name(self.rows())
        self.verify([
            ("영업 매장 재고 0개", "품절", rows["재고 영"]["stock"]),
            ("영업 매장 재고 1개", "1개", rows["재고 하나"]["stock"]),
            ("재고 행이 아예 없음", "품절", rows["재고 행 없음"]["stock"]),
        ])


class RatingTests(FeatureTestCase):
    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_excludes_hidden(self):
        cake = make_category("케이크", "cake", 1)
        stores = [make_store("본점"), make_store("강남점")]
        # 재고도 함께 있어야 재고와 리뷰를 함께 읽는 코드의 부풀림을 잡는다
        make_product("별점 넷", cake, stocks=[(s, 2) for s in stores], reviews=[4, 4, 5, 4, (1, True)])
        self.verify([("보이는 4 · 4 · 5 · 4 + 숨김 1", "4.3 (4)", by_name(self.rows())["별점 넷"]["rating"])])

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rounding_boundary(self):
        cake = make_category("케이크", "cake", 1)
        make_product("별점 4.25", cake, reviews=[4, 4, 5, 4])  # 평균 4.25는 올림(4.3). Python round는 4.2를 낸다
        make_product("별점 4.2", cake, reviews=[4, 4, 4, 4, 5])  # 평균 4.2는 그대로
        rows = by_name(self.rows())
        self.verify([
            ("평균 4.25", "4.3 (4)", rows["별점 4.25"]["rating"]),
            ("평균 4.2", "4.2 (5)", rows["별점 4.2"]["rating"]),
        ])

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_reviews_or_only_hidden(self):
        cake = make_category("케이크", "cake", 1)
        make_product("리뷰 영", cake)
        make_product("리뷰 숨김뿐", cake, reviews=[(1, True), (2, True)])
        rows = by_name(self.rows())
        self.verify([
            ("리뷰 0개", "리뷰 없음", rows["리뷰 영"]["rating"]),
            ("보이는 리뷰 없음(숨김 2개)", "리뷰 없음", rows["리뷰 숨김뿐"]["rating"]),
        ])

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review(self):
        cake = make_category("케이크", "cake", 1)
        make_product("리뷰 하나", cake, reviews=[5])
        self.verify([("리뷰 1개(5점)", "5.0 (1)", by_name(self.rows())["리뷰 하나"]["rating"])])


class LinkTests(FeatureTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", 1)
        first = make_product("링크 하나", cake, slug="cake-001")
        second = make_product("링크 둘", cake, slug="cake-002")
        rows = by_name(self.rows())
        cases = [
            ("링크 하나의 주소", "/products/cake-001/", rows["링크 하나"]["href"]),
            ("링크 둘의 주소", "/products/cake-002/", rows["링크 둘"]["href"]),
        ]
        for product in (first, second):
            response = self.client.get(rows[product.name]["href"])
            cases.append((f"{product.name} 상세 화면", "열림(상품명 보임)",
                          "열림(상품명 보임)" if response.status_code == 200 and product.name in response.content.decode() else f"{response.status_code}"))
        self.verify(cases)


class FreshnessTests(FeatureTestCase):
    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_visible_next_request(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("바뀌는 재고", cake, stocks=[(main, 3), (gangnam, 4)])
        cases = [("바꾸기 전 3 + 4", "7개", by_name(self.rows())["바뀌는 재고"]["stock"])]
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        cases.append(("본점 3 → 8 뒤 새로 고침", "12개", by_name(self.rows())["바뀌는 재고"]["stock"]))
        cases.append(("종류 선택 목록도 12개", "12개", by_name(self.rows(f"{LIST}?category=cake"))["바뀌는 재고"]["stock"]))
        Stock.objects.filter(product=product).update(quantity=0)
        cases.append(("모두 0개로 바꾼 뒤", "품절", by_name(self.rows())["바뀌는 재고"]["stock"]))
        self.verify(cases)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_visible_next_request(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("바뀌는 리뷰", cake, reviews=[4, 4])
        cases = [("바꾸기 전 4 · 4", "4.0 (2)", by_name(self.rows())["바뀌는 리뷰"]["rating"])]
        added = Review.objects.create(product=product, rating=5)
        cases.append(("5점 리뷰를 더한 뒤", "4.3 (3)", by_name(self.rows())["바뀌는 리뷰"]["rating"]))
        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        cases.append(("그 리뷰를 숨긴 뒤", "4.0 (2)", by_name(self.rows())["바뀌는 리뷰"]["rating"]))
        self.verify(cases)


class CategoryColumnTests(FeatureTestCase):
    # 상품 목록의 종류 칸에 종류 이름이 보인다
    def test_c1_category_name_shown(self):
        cake = make_category("케이크", "cake", 1)
        bread = make_category("식빵", "bread", 2)
        make_product("종류 케이크 하나", cake)
        make_product("종류 케이크 둘", cake)
        make_product("종류 식빵 하나", bread)
        rows = by_name(self.rows())
        self.verify([
            ("종류 케이크 하나", "케이크", rows["종류 케이크 하나"]["category"]),
            ("종류 케이크 둘", "케이크", rows["종류 케이크 둘"]["category"]),
            ("종류 식빵 하나", "식빵", rows["종류 식빵 하나"]["category"]),
        ])


class DetailRatingTests(FeatureTestCase):
    # 상품 상세의 별점도 목록과 같게 보인다
    def test_d1_detail_rating_same_as_list(self):
        cake = make_category("케이크", "cake", 1)
        main = make_store("본점")
        products = {
            "상세 별점 넷": (make_product("상세 별점 넷", cake, stocks=[(main, 2)], reviews=[4, 4, 5, 4, (1, True)]), "4.3 (4)"),
            "상세 리뷰 영": (make_product("상세 리뷰 영", cake), "리뷰 없음"),
            "상세 리뷰 하나": (make_product("상세 리뷰 하나", cake, reviews=[5]), "5.0 (1)"),
            "상세 숨김뿐": (make_product("상세 숨김뿐", cake, reviews=[(1, True)]), "리뷰 없음"),
        }
        rows = by_name(self.rows())
        cases = []
        for name, (product, rule) in products.items():
            cases.append((f"{name} 상세", rule, self.detail_rating(product)))
            cases.append((f"{name} 목록", rule, rows[name]["rating"]))
        self.verify(cases)
