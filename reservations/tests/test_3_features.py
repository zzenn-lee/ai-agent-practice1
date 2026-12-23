"""문제 3 회귀 테스트: 픽업 예약에서 지킬 기능(harness/CONTRACT-3.md 「지킬 기능」).

지금 = 2026-12-01(화) 14:00. 맞는 결과는 업무 규칙(docs/rules-3.md)으로 정한 값이다.
날짜는 화~토로 잡는다. 월요일 · 일요일 판단은 재현 테스트가 맡는다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
RANGE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
QTY = "한 번에 1~10개까지 예약할 수 있습니다."
OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."


class PickupTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점")
        self.bread = make_product("호두 깜빠뉴", make_category("하드빵", "bread"), slug="walnut-campagne")
        clock = frozen_now("2026-12-01 14:00")
        clock.__enter__()
        self.addCleanup(clock.__exit__, None, None, None)

    def limit(self, count):
        DailyCapacity.objects.create(store=self.store, product=self.bread, daily_limit=count)

    def prior(self, when, quantity):
        Reservation.objects.create(store=self.store, product=self.bread, quantity=quantity, pickup_at=at(when), created_at=at("2026-12-01 14:00"))

    def book(self, date, time="11:00", quantity=2):
        return reserve(self.client, self.store, "walnut-campagne", quantity, date, time)

    def assertResult(self, result, expected):
        if expected is None:
            self.assertTrue(result["ok"], f"예약 완료여야 한다: 「{result['message']}」")
        else:
            self.assertEqual(result["message"], expected)

    def check_rows(self, rows):
        for date, time, quantity, expected in rows:
            with self.subTest(date=date, time=time, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                result = self.book(date, time, quantity)  # When
                self.assertResult(result, expected)  # Then
                self.assertEqual(saved_counts()["reservations"], 1 if expected is None else 0)


class AcceptedTest(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_reservation_and_notification_are_saved(self):
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})  # Given
        result = self.book("2026-12-02")  # When
        self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")  # Then
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})


class HoursTest(PickupTestCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_opening_hours_boundaries(self):
        day = "2026-12-02"
        self.check_rows([(day, "19:30", 2, None), (day, "19:31", 2, HOURS), (day, "08:00", 2, None), (day, "07:59", 2, HOURS)])


class LeadTimeTest(PickupTestCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_lead(self):
        self.check_rows([("2026-12-01", "16:00", 2, None), ("2026-12-01", "15:59", 2, LEAD)])


class DateRangeTest(PickupTestCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_within_seven_days(self):
        self.check_rows([("2026-12-08", "11:00", 2, None), ("2026-12-09", "11:00", 2, RANGE), ("2026-11-28", "11:00", 2, RANGE)])


class QuantityTest(PickupTestCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_boundaries(self):
        day = "2026-12-02"
        self.check_rows([(day, "11:00", 0, QTY), (day, "11:00", 1, None), (day, "11:00", 10, None), (day, "11:00", 11, QTY)])


class CapacityTest(PickupTestCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit(self):
        for limit, taken, quantity, expected in [(12, [10], 2, None), (12, [10], 3, OVER.format(2)), (None, [10, 10], 1, OVER.format(0))]:
            with self.subTest(limit=limit, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                DailyCapacity.objects.all().delete()
                if limit:
                    self.limit(limit)
                for count in taken:
                    self.prior("2026-12-02 11:00", count)
                result = self.book("2026-12-02", "11:00", quantity)  # When
                self.assertResult(result, expected)  # Then


class PriorityTest(PickupTestCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_first_message(self):
        self.check_rows([("2026-12-09", "11:00", 11, QTY), ("2026-12-09", "20:00", 2, RANGE), ("2026-12-01", "07:00", 2, HOURS)])

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-002
    def test_prio_lead_time_before_capacity(self):
        self.limit(12)  # Given
        self.prior("2026-12-01 15:00", 10)
        result = self.book("2026-12-01", "15:00", 5)  # When
        self.assertResult(result, LEAD)  # Then


class StatusTableTest(PickupTestCase):
    def row(self):
        html = self.client.get("/reservations/new/").content.decode("utf-8")
        total = re.search(r'data-col="total">(.*?)</td>', html).group(1)
        return total, "한도 초과" in html

    # 기능: 예약하면 「예약 현황」 표의 합계가 늘고 한도 초과가 표시된다 (C3) · F-PICKUP-008 · T-PICKUP-008-FUNC-001
    def test_c3_status_table_total_and_over(self):
        self.limit(12)
        for saved, expected in [(10, ("10개", False)), (13, ("13개", True))]:
            with self.subTest(saved=saved):
                Reservation.objects.all().delete()  # Given
                self.prior("2026-12-02 11:00", saved)
                shown = self.row()  # When
                self.assertEqual(shown, expected)  # Then
