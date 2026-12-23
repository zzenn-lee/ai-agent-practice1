"""문제 3 재현 테스트: 휴무 요일과 하루 한도. 고치기 전에는 실패가 정상이다."""

from reservations.models import Reservation
from reservations.tests.flow import saved_counts
from reservations.tests.test_3_features import OVER, PickupTestCase

CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."


class PickupProblemTest(PickupTestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c1_closed_weekday(self):
        for date, time, expected in [("2026-12-07", "11:00", CLOSED), ("2026-12-06", "11:00", None), ("2026-12-07", "07:00", CLOSED)]:
            with self.subTest(date=date, time=time):
                Reservation.objects.all().delete()  # Given
                result = self.book(date, time)  # When
                self.assertResult(result, expected)  # Then
                self.assertEqual(saved_counts()["reservations"], 1 if expected is None else 0)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-010 · T-PICKUP-010-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        self.limit(12)
        rows = [("2026-12-02 11:00", 3, OVER.format(2)), ("2026-12-02 11:00", 2, None), ("2026-12-03 11:00", 10, None),
                ("2026-12-02 08:00", 3, OVER.format(2)), ("2026-12-02 19:30", 3, OVER.format(2))]
        for prior, quantity, expected in rows:
            with self.subTest(prior=prior, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                self.prior(prior, 10)
                result = self.book("2026-12-02", "12:00", quantity)  # When
                self.assertResult(result, expected)  # Then
