"""기능 · 테스트 ID 검사 — 형식 · 중복 + 문제 1 · 2 행(catalog 테스트).

`notes/FEATURE_MAP.md`를 읽는다. 문제 1 행은 테스트 이름이 실제로 있는지만, 문제 2 행은 주석의 ID까지 본다.
`test_N_features` · `test_N_problem`이 아니라 검사 도구가 집계하지 않는다(`manage.py test`로 돈다).
"""

from django.test import SimpleTestCase

from catalog.tests import ids

HEADER = "| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |\n|---|---|---|---|---|\n"


def fake_map(*rows):
    return HEADER + "\n".join(rows) + "\n"


GOOD_ROW = "| F-PRICING-001 | 골드 회원가 | a.py:f | T-PRICING-001-FUNC-001 → test_p1_a · T-PRICING-001-FUNC-002 → test_p1_b | CONTRACT-2 P1 |"
GOOD_SOURCE = (
    "class X:\n"
    "    # 기능: 골드 회원가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001\n"
    "    def test_p1_a(self):\n        pass\n\n"
    "    # 기능: 골드 회원가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002\n"
    "    def test_p1_b(self):\n        pass\n"
)


class RealMapTests(SimpleTestCase):
    """실제 매핑 파일 검사."""

    def setUp(self):
        self.rows = ids.parse_map(ids.read_map())

    def fail_on(self, errors):
        if errors:
            self.fail(ids.report(errors))

    def test_ids_map_has_rows(self):
        self.assertTrue(self.rows, "FEATURE_MAP.md에서 기능 행을 하나도 읽지 못했다")

    def test_ids_format(self):
        self.fail_on(ids.check_format(self.rows))

    def test_ids_no_duplicates(self):
        self.fail_on(ids.check_duplicates(self.rows))

    def test_ids_test_id_matches_feature_id(self):
        self.fail_on(ids.check_consistency(self.rows))

    def test_ids_problem_1_2_test_names_exist(self):
        rows = ids.rows_for_problems(self.rows, (1, 2))
        self.fail_on(ids.check_names(rows, ids.sources_for((1, 2))))

    def test_ids_problem_2_comments_match_map(self):
        self.fail_on(ids.check_comments(self.rows, ids.sources_for((2,))))


class CheckerCatchesTests(SimpleTestCase):
    """검사 함수가 어긋남을 실제로 잡는지 가짜 표 · 가짜 테스트 파일로 확인한다."""

    def rows(self, *lines):
        return ids.parse_map(fake_map(*lines))

    def test_ids_good_fake_map_passes(self):
        rows = self.rows(GOOD_ROW)
        sources = {2: {"test_2_features.py": GOOD_SOURCE}}
        self.assertEqual(ids.check_format(rows), [])
        self.assertEqual(ids.check_duplicates(rows), [])
        self.assertEqual(ids.check_consistency(rows), [])
        self.assertEqual(ids.check_names(rows, sources), [])
        self.assertEqual(ids.check_comments(rows, sources), [])

    def test_ids_catches_bad_format(self):
        rows = self.rows(
            "| F-PRICE-1 | x | a.py:f | T-PRICING-001-FUNC-1 → test_a | CONTRACT-2 P1 |",
            "| F-PRICING-002 | y | a.py:f | T-PRICING-002-FUNC-001 test_b | 문제 2 |",
        )
        errors = ids.check_format(rows)
        self.assertGreaterEqual(len(errors), 4, errors)

    def test_ids_catches_duplicates(self):
        rows = self.rows(GOOD_ROW, GOOD_ROW)
        errors = ids.check_duplicates(rows)
        self.assertEqual(len(errors), 3, errors)  # 기능 ID 1 + 테스트 ID 2

    def test_ids_catches_test_id_of_other_feature(self):
        rows = self.rows("| F-PRICING-001 | x | a.py:f | T-PRICING-002-FUNC-001 → test_a | CONTRACT-2 P1 |")
        self.assertEqual(len(ids.check_consistency(rows)), 1)
        rows = self.rows("| F-PRICING-001 | x | a.py:f | T-PICKUP-001-FUNC-001 → test_a | CONTRACT-2 P1 |")
        self.assertEqual(len(ids.check_consistency(rows)), 1)

    def test_ids_catches_missing_test_name(self):
        rows = self.rows(GOOD_ROW)
        sources = {2: {"test_2_features.py": "    def test_p1_a(self):\n        pass\n"}}
        errors = ids.check_names(rows, sources)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("test_p1_b", errors[0])

    def test_ids_skips_rows_without_tests(self):
        rows = self.rows("| F-PRICING-001 | x | a.py:f |  | CONTRACT-2 P1 |")
        self.assertEqual(ids.check_names(rows, {}), [])

    def test_ids_catches_comment_problems(self):
        rows = self.rows(GOOD_ROW)
        source = (
            "    def test_p1_a(self):\n        pass\n\n"  # 주석 없음
            "    # 기능: 다른 이름 (P1) · F-PRICING-009 · T-PRICING-001-FUNC-002\n"  # 이름 · 기능 ID · 함수 이름 어긋남
            "    def test_p1_b_wrong(self):\n        pass\n\n"
            "    # 기능: 골드 회원가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-077\n"  # 매핑에 없는 T-ID
            "    def test_p1_c(self):\n        pass\n"
        )
        errors = ids.check_comments(rows, {2: {"test_2_features.py": source}})
        self.assertEqual(len(errors), 5, errors)  # 주석 없음 1 + 함수 이름 · 기능 ID · 기능 이름 3 + 매핑에 없는 T-ID 1

    def test_ids_comment_not_checked_for_problem_1(self):
        rows = self.rows(GOOD_ROW)
        errors = ids.check_comments(rows, {1: {"test_1_features.py": "    def test_p1_a(self):\n        pass\n"}})
        self.assertEqual(errors, [])
