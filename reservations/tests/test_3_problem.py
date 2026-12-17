"""문제 3 픽업 예약 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

운영팀이 본 두 증상(휴무 요일 판단 · 하루 한도 합계)이 업무 규칙(docs/rules-3.md RP1 · RP6)대로 나오는지 본다.
지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 정답으로 옮겨 적지 않았다.
지금 시각은 2026-12-01(화) 14:00 서울로 고정한다. 테스트 이름의 첫 토막(c1 · c2)이 harness/CONTRACT-3.md 「재현 테스트」 표의 번호다.
"""

from reservations.tests.flow import frozen_now, make_pickup_store, reserve
from reservations.tests.test_3_features import DONE, NOW, PickupCase, over

MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."


class ClosedWeekdayTests(PickupCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_other_days_accepted(self):
        gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)  # 일요일 휴무인 매장
        rows = [  # (매장, 날짜, 시각, 정답)
            (self.store, "2026-12-07", "11:00", MSG_CLOSED),  # E2 월요일은 본점 휴무
            (self.store, "2026-12-06", "11:00", DONE),  # E3 일요일은 본점 휴무가 아니다
            (self.store, "2026-12-07", "19:45", MSG_CLOSED),  # 휴무(RP1)가 영업시간(RP2)보다 먼저 걸린다(제약 1)
            (gangnam, "2026-12-06", "11:00", "선택한 날(일요일)은 강남점 휴무일입니다."),  # 휴무 요일은 매장 설정을 따른다
            (gangnam, "2026-12-07", "11:00", DONE),
        ]
        for store, date, time, want in rows:
            with self.subTest(매장=store.name, 날짜=date, 시각=time):
                self.book_before([])  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, store, "walnut-campagne", 2, date, time)
                self.check(want, result)  # Then


class DailyTotalTests(PickupCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_day_total_across_times(self):
        rows = [  # (먼저 있던 예약, 이번 수량, 정답) — 이번 예약은 12-02 12:00, 한도 12
            ([("2026-12-02 11:00", 10)], 3, over(2)),  # E8 10 + 3 = 13 > 12
            ([("2026-12-02 11:00", 10)], 2, DONE),  # E9 10 + 2 = 12, 한도를 딱 채운다
            ([("2026-12-02 08:00", 10)], 3, over(2)),  # 08:00 서울은 UTC로 전날이지만 서울 날짜 12-02로 더한다
            ([("2026-12-02 11:00", 6), ("2026-12-02 15:00", 4)], 3, over(2)),  # 시각이 여럿이어도 6 + 4 + 3 = 13 > 12
        ]
        for prior, quantity, want in rows:
            with self.subTest(먼저=prior, 수량=quantity):
                self.book_before(prior)  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")
                self.check(want, result)  # Then
