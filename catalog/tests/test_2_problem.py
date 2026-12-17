"""문제 2 회원가 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

문제: 골드 회원 금액이 화면마다 다르다(장바구니만 10원 높고, 할인율을 바꿔도 일부 화면이 따라가지 않는다).
테스트 이름의 첫 토막(c1 · g1 · g2)이 harness/CONTRACT-2.md 「재현 테스트」 표의 번호다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class PricingProblemTests(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_same_as_detail_price(self):
        # Given
        make_product("호두 깜빠뉴", make_category(slug="c-c1"), price=4350, slug="walnut-campagne")
        # When
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then (규칙: 4,350 × 90 ÷ 100 = 3,915 → 3,910원, 3,910 × 2 = 7,820원)
        problems = []
        if seen["cart_unit"] != seen["detail"]:
            problems.append(f"장바구니 단가 {seen['cart_unit']} · 상세 회원가 {seen['detail']}(규칙으로 계산한 값 3,910원)")
        if seen["cart_total"] != seen["order_total"]:
            problems.append(f"장바구니 합계 {seen['cart_total']} · 주문 금액 {seen['order_total']}(규칙으로 계산한 값 7,820원)")
        if problems:
            self.fail(" | ".join(problems))

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_rate_setting_followed_by_five_screens(self):
        # Given
        make_product("호두 깜빠뉴", make_category(slug="c-g1"), price=4350, slug="walnut-campagne")
        # When (할인율 15%는 이 테스트 안에서만 덮어쓴다)
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then (규칙: 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원, 배너 「골드 회원 15% 할인」)
        if not all(ok for ok, _ in report.values()):
            self.fail(describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_from_one_setting_without_literals(self):
        # Given (앱 코드 그대로)
        # When
        found = source_report()
        # Then
        problems = []
        if len(found["setting_reads"]) != 1:
            problems.append(f"설정 참조 {len(found['setting_reads'])}곳(규칙: 1곳): {found['setting_reads']}")
        if found["literals"]:
            problems.append(f"하드코딩 {len(found['literals'])}곳(규칙: 0곳): {found['literals']}")
        if problems:
            self.fail(" | ".join(problems))
