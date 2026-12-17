"""문제 3 픽업 예약 — 지킬 기능(회귀 테스트: 고치기 전후 모두 통과).

맞다고 볼 값은 업무 규칙(docs/rules-3.md RP1~RP6 · 제약 · 결정 테이블)으로 계산해 직접 적었다. 지금 화면 값을 베끼지 않았다.
값은 화면에 보이는 글자(결과 문구 · 예약 현황 표)와 저장된 수(예약 · 알림)로만 확인한다.
지금 시각은 2026-12-01(화) 14:00 서울로 고정한다(수업 시각과 상관없이 같은 결과). 테스트 이름의 첫 토막(ok · rp2 · prio …)이
harness/CONTRACT-3.md 「지킬 기능」 표의 번호다. 휴무 요일(월요일) 판단과 같은 날 합계는 재현 테스트(test_3_problem.py)가 맡는다
— 그래서 여기서는 픽업 날짜를 화~토요일로 잡고, 한도는 같은 시각의 예약으로만 센다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
DONE = "예약 완료"  # 접수되면 결과 문구가 「예약 완료: 확인 번호 …」로 시작한다
SAVED = {DONE: {"reservations": 1, "notifications": 1}}  # 거절이면 아무것도 저장하지 않는다(제약 2)
NOTHING = {"reservations": 0, "notifications": 0}
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."


def over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupCase(TestCase):
    """본점(08:00~20:00, 월요일 휴무)과 호두 깜빠뉴(본점 하루 한도 12개)를 만든다."""

    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug="walnut-campagne")
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def book_before(self, prior, product=None):
        """먼저 있던 예약 [(픽업 일시, 수량)]을 저장한다. 저장은 화면의 검사를 거치지 않으니 한도를 넘는 예약도 만들 수 있다."""
        Reservation.objects.all().delete()
        for when, quantity in prior:
            Reservation.objects.create(
                store=self.store, product=product or self.product, quantity=quantity, pickup_at=at(when), created_at=at(NOW)
            )
        self.already = saved_counts()

    def check(self, want, result):
        """화면 결과 문구와 저장된 수가 규칙의 결과와 같은가. want = DONE 또는 거절 안내 문구."""
        shown = DONE if result["ok"] else result["message"]
        now_saved = saved_counts()  # 먼저 있던 예약은 이번 요청이 저장한 것이 아니라서 뺀다
        saved = {key: now_saved[key] - self.already[key] for key in now_saved}
        stored = SAVED.get(want, NOTHING)
        note = (
            f"규칙: 「{want}」 · 예약 {stored['reservations']}건 · 알림 {stored['notifications']}건 / "
            f"지금: 「{result['message']}」 · 예약 {saved['reservations']}건 · 알림 {saved['notifications']}건"
        )
        self.assertEqual(shown, want, note)
        self.assertEqual(saved, stored, note)


class AcceptTests(PickupCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_accepted_saves_one_reservation_and_notification(self):
        for date, time, quantity, want in [("2026-12-02", "11:00", 2, DONE)]:  # 정답 데이터셋 한 줄 = subTest 한 행
            with self.subTest(날짜=date, 시각=time, 수량=quantity):
                self.book_before([])  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)
                self.check(want, result)  # Then


class HoursTests(PickupCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours_until_30_minutes_before_closing(self):
        for time, want in [("19:30", DONE), ("19:31", MSG_HOURS), ("08:00", DONE), ("07:59", MSG_HOURS)]:
            with self.subTest(시각=time):
                self.book_before([])  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", time)
                self.check(want, result)  # Then


class LeadTimeTests(PickupCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        for time, want in [("16:00", DONE), ("15:59", MSG_LEAD)]:  # 지금 14:00
            with self.subTest(시각=time):
                self.book_before([])  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-01", time)
                self.check(want, result)  # Then


class DaysTests(PickupCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        for date, want in [("2026-12-08", DONE), ("2026-12-09", MSG_DAYS)]:  # 오늘 12-01, 7일째 12-08
            with self.subTest(날짜=date):
                self.book_before([])  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", 2, date, "11:00")
                self.check(want, result)  # Then


class QuantityTests(PickupCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        for quantity, want in [(1, DONE), (10, DONE), (11, MSG_QTY), (0, MSG_QTY)]:
            with self.subTest(수량=quantity):
                self.book_before([])  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "11:00")
                self.check(want, result)  # Then


class CapacityTests(PickupCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit_shows_remaining(self):
        default_limit_bread = make_product("우유 식빵", make_category("식빵", "loaf"), slug="milk-loaf")  # 한도 행이 없는 상품(기본 20개)
        rows = [  # (먼저 있던 예약, 상품, 이번 수량, 이번 예약 일시, 정답)
            ([("2026-12-02 11:00", 10)], "walnut-campagne", 3, "2026-12-02 11:00", over(2)),  # 10 + 3 = 13 > 12
            ([("2026-12-02 11:00", 10)], "walnut-campagne", 2, "2026-12-02 11:00", DONE),  # 10 + 2 = 12, 한도를 딱 채운다
            ([("2026-12-03 11:00", 10)], "walnut-campagne", 10, "2026-12-02 11:00", DONE),  # 다른 날 예약은 세지 않는다
            ([("2026-12-02 11:00", 10)], "milk-loaf", 10, "2026-12-02 11:00", DONE),  # 기본 한도 20: 10 + 10 = 20
            ([("2026-12-02 11:00", 11)], "milk-loaf", 10, "2026-12-02 11:00", over(9)),  # 11 + 10 = 21 > 20
        ]
        for prior, slug, quantity, pickup, want in rows:
            with self.subTest(먼저=prior, 상품=slug, 수량=quantity):
                self.book_before(prior, product=self.product if slug == "walnut-campagne" else default_limit_bread)  # Given
                date, time = pickup.split(" ")
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, slug, quantity, date, time)
                self.check(want, result)  # Then


class PriorityTests(PickupCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        rows = [  # (먼저 있던 예약, 이번 수량, 날짜, 시각, 정답) — 규칙 둘을 함께 어긴다
            ([], 11, "2026-12-09", "11:00", MSG_QTY),  # 수량(RP5)과 날짜 범위(RP4) → 수량
            ([], 2, "2026-12-14", "11:00", MSG_DAYS),  # 날짜 범위(RP4)와 휴무일(RP1, 월요일) → 날짜 범위
            ([], 2, "2026-12-01", "07:00", MSG_HOURS),  # 영업시간(RP2)과 2시간(RP3) → 영업시간
            ([("2026-12-01 15:00", 10)], 3, "2026-12-01", "15:00", MSG_LEAD),  # 2시간(RP3)과 한도(RP6) → 2시간
        ]
        for prior, quantity, date, time, want in rows:
            with self.subTest(수량=quantity, 날짜=date, 시각=time):
                self.book_before(prior)  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)
                self.check(want, result)  # Then


class StatusTests(PickupCase):
    def status_rows(self):
        html = self.client.get("/reservations/new/").content.decode("utf-8")
        table = html.split('id="reservation-status"', 1)[1].split("</table>", 1)[0]
        rows = []
        for tr in table.split("<tr>")[1:]:
            cells = re.findall(r'data-col="(\w+)">(.*?)</td>', tr, flags=re.S)
            if cells:
                rows.append({col: " ".join(re.sub(r"<[^>]+>", "", text).split()) for col, text in cells})
        return rows

    # 기능: 예약 현황 표는 저장된 예약을 픽업 날짜 · 매장 · 상품별로 더해 보여 준다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_st_status_table_sums_reservations_by_date_store_product(self):
        label = "본점 (08:00~20:00, 월요일 휴무)"
        rows = [  # (먼저 저장된 예약, 정답 표 행 [(날짜, 합계, 한도, 상태)])
            ([("2026-12-02 11:00", 10), ("2026-12-02 12:00", 2)], [("12-02(수)", "12개", "12개", "정상")]),  # 시각이 달라도 한 행
            ([("2026-12-02 08:00", 1)], [("12-02(수)", "1개", "12개", "정상")]),  # 08:00 서울은 UTC로 전날이지만 서울 날짜로 묶는다
            ([("2026-12-02 11:00", 13)], [("12-02(수)", "13개", "12개", "한도 초과")]),  # 13 > 12
            ([("2026-12-02 11:00", 3), ("2026-12-03 11:00", 4)], [("12-02(수)", "3개", "12개", "정상"), ("12-03(목)", "4개", "12개", "정상")]),
        ]
        for prior, want in rows:
            with self.subTest(예약=prior):
                self.book_before(prior)  # Given
                seen = self.status_rows()  # When
                shown = [(r["date"], r["total"], r["limit"], r["state"]) for r in seen]  # Then
                self.assertEqual(shown, want, f"규칙: {want} / 지금: {shown}")
                self.assertEqual({(r["store"], r["product"]) for r in seen}, {(label, "호두 깜빠뉴")})
