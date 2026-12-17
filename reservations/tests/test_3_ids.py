"""기능 · 테스트 ID 검사 — 형식 · 중복 + 문제 3 행(reservations 테스트).

공통 로직은 `catalog/tests/ids.py`다. 문제 3 테스트는 주석의 ID까지 본다.
`test_N_features` · `test_N_problem`이 아니라 검사 도구가 집계하지 않는다(`manage.py test`로 돈다).
"""

from django.test import SimpleTestCase

from catalog.tests import ids


class PickupIdTests(SimpleTestCase):
    def setUp(self):
        self.rows = ids.parse_map(ids.read_map())

    def fail_on(self, errors):
        if errors:
            self.fail(ids.report(errors))

    def test_ids_format(self):
        self.fail_on(ids.check_format(self.rows))

    def test_ids_no_duplicates(self):
        self.fail_on(ids.check_duplicates(self.rows))

    def test_ids_problem_3_test_names_exist(self):
        rows = ids.rows_for_problems(self.rows, (3,))
        self.fail_on(ids.check_names(rows, ids.sources_for((3,))))

    def test_ids_problem_3_comments_match_map(self):
        self.fail_on(ids.check_comments(self.rows, ids.sources_for((3,))))
