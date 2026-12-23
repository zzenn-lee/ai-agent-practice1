"""ID 검사: reservations 테스트와 notes/FEATURE_MAP.md의 ID(CLAUDE.md 「이름 규칙」)."""

from django.test import SimpleTestCase

from catalog.tests import ids


class IdTest(SimpleTestCase):
    def assertNoErrors(self, errors):
        self.assertEqual(errors, [], "\n" + "\n".join(errors))

    # ID 형식이 규칙과 같다
    def test_id_format(self):
        self.assertTrue(ids.map_rows(ids.read_map()), "매핑 표를 읽지 못했다")
        self.assertNoErrors(ids.format_errors(ids.read_map()))

    # ID가 겹치지 않는다
    def test_id_unique(self):
        self.assertNoErrors(ids.duplicate_errors(ids.read_map(), "reservations"))

    # 매핑과 테스트 주석이 어긋나지 않는다
    def test_id_matches_tests(self):
        self.assertNoErrors(ids.mismatch_errors(ids.read_map(), "reservations"))
