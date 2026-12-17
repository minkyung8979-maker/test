"""문제 2 회원가 — 지킬 기능(회귀 테스트: 고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-2.md P1~P4)으로 계산해 직접 적었다. 지금 화면 값을 베끼지 않았다.
값은 화면에 보이는 글자(목록 · 상세 · 장바구니 · 주문 완료 · 머리글 배너)로만 확인한다.
테스트 이름의 첫 토막(p1 · p2 …)이 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.
골드 등급의 장바구니 단가는 알려진 버그(C1)라 여기서 확인하지 않는다 — test_2_problem.py가 맡는다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

BANNER_10 = "골드 회원 10% 할인"


class PricingFeatureTests(TestCase):
    def verify(self, seen, expected):
        """expected = {화면 키: 규칙으로 계산한 글자}. 화면에 보인 글자와 하나씩 견준다."""
        for screen, want in expected.items():
            self.assertEqual(seen[screen], want, f"{screen}: 규칙으로 계산한 값 {want!r} · 지금 코드가 낸 값 {seen[screen]!r}")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_on_every_screen(self):
        dataset = [  # 체크리스트의 정답 데이터셋 한 줄 = 한 행: (등급, 정가, 수량, 화면별 정답)
            ("basic", 4350, 1, {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원"}),
            ("gold", 4350, 1, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),  # 골드 장바구니 단가는 C1이 맡는다
            ("basic", 2995, 3, {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "order_unit": "2,995원",
                                "cart_line": "8,985원", "cart_total": "8,985원", "order_total": "8,985원", "banner": ""}),
        ]
        for tier, price, quantity, expected in dataset:
            with self.subTest(등급=tier, 정가=price, 수량=quantity):
                # Given
                slug = f"p1-{tier}-{price}"
                make_product("호두 깜빠뉴", make_category(slug=f"c-{slug}"), price=price, slug=slug)
                # When
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)
                # Then
                self.verify(seen, expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_cuts_rate_and_floors_to_ten(self):
        dataset = [(4350, "3,910원"), (5000, "4,500원")]  # 버릴 끝자리가 있다 · 없다
        for price, want in dataset:
            with self.subTest(정가=price):
                # Given
                slug = f"p2-{price}"
                make_product("호두 깜빠뉴", make_category(slug=f"c-{slug}"), price=price, slug=slug)
                # When
                seen = screen_prices(self.client, slug, quantity=1, tier="gold")
                # Then
                self.verify(seen, {"list": want, "detail": want, "order_unit": want})

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_amount_and_order_total_by_gold_order(self):
        # Given
        for price in (4350, 5000):
            make_product("상품", make_category(slug=f"c-p3-{price}"), price=price, slug=f"p3-{price}")
        dataset = [  # (담는 것 [(정가, 수량)], 줄 금액, 주문 금액)
            ([(4350, 2)], {4350: "7,820원"}, "7,820원"),
            ([(4350, 2), (5000, 1)], {4350: "7,820원", 5000: "4,500원"}, "12,320원"),
        ]
        for items, want_lines, want_total in dataset:
            with self.subTest(담는것=items):
                # When
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for price, quantity in items:
                    self.client.post(f"/cart/add/p3-{price}/", {"quantity": quantity})
                page = self.client.post("/order/", follow=True).content.decode("utf-8")
                lines = {row["slug"]: row["line_total"] for row in _rows(page, "data-line")}
                # Then
                for price, want in want_lines.items():
                    self.assertEqual(lines.get(f"p3-{price}"), want, f"정가 {price:,}원 줄 금액: 규칙으로 계산한 값 {want!r} · 지금 코드가 낸 값 {lines.get(f'p3-{price}')!r}")
                total = _text(page, "order-total")
                self.assertEqual(total, want_total, f"주문 금액: 규칙으로 계산한 값 {want_total!r} · 지금 코드가 낸 값 {total!r}")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        # Given
        make_product("호두 깜빠뉴", make_category(slug="c-p4"), price=4350, slug="p4")
        for screen in ("상품 상세", "예약 접수"):  # 정답 데이터셋 한 줄(할인율 10%인 골드 등급)을 배너가 그려지는 두 화면에서 본다
            with self.subTest(화면=screen):
                # When
                set_tier(self.client, "gold")
                url = "/products/p4/" if screen == "상품 상세" else "/reservations/new/"
                page = self.client.get(url).content.decode("utf-8")
                # Then
                banner = _text(page, "member-banner")
                self.assertEqual(banner, BANNER_10, f"{screen} 배너: 규칙으로 계산한 값 {BANNER_10!r} · 지금 코드가 낸 값 {banner!r}")
