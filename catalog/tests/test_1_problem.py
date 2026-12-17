"""문제 1 상품 목록 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

문제: 상품이 늘수록 목록이 느려진다 → 목록을 여는 쿼리 수가 상품 수를 따라 늘어난다.
테스트 이름의 첫 토막(g1)이 harness/CONTRACT-1.md 「재현 테스트」 표의 번호다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

QUERY_LIMIT = 8  # 통과 기준: 상품 수와 무관하게 이 개수 이하


class QueryCountTests(TestCase):
    def open_list(self):
        """/products/를 한 번 열 때 (쿼리 수, 화면에 보인 상품 줄 수)."""
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        return len(captured.captured_queries), response.content.count(b"data-product=")

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_independent_of_product_count(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category, stores)
        few, few_rows = self.open_list()
        make_products(20, category, stores)  # 모두 25개
        many, many_rows = self.open_list()
        problems = []
        if (few_rows, many_rows) != (5, 25):
            problems.append(f"화면 줄 수가 5줄 · 25줄이 아니라 {few_rows}줄 · {many_rows}줄")
        if many != few:
            problems.append(f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가)")
        elif many > QUERY_LIMIT:
            problems.append(f"쿼리 {many}개로 {QUERY_LIMIT}개를 넘음(상품 5개 · 25개 모두 같은 수)")
        if problems:
            self.fail(" | ".join(problems))
