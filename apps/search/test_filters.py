from datetime import date
from unittest import TestCase
from urllib.parse import parse_qs

from .filters import filter_query, overlaps_period, parse_period


class SearchFilterTests(TestCase):
    def test_overlap_and_inclusive_boundaries(self):
        row = {"start_date": date(2026, 12, 10), "end_date": date(2027, 1, 10)}
        self.assertTrue(overlaps_period(row, date(2027, 1, 10), None))
        self.assertTrue(overlaps_period(row, None, date(2026, 12, 10)))
        self.assertTrue(overlaps_period(row, date(2026, 12, 20), date(2026, 12, 25)))
        self.assertFalse(overlaps_period(row, date(2027, 1, 11), None))
        self.assertFalse(overlaps_period(row, None, date(2026, 12, 9)))

    def test_unknown_period(self):
        row = {"start_date": None, "end_date": date(2027, 1, 10)}
        self.assertTrue(overlaps_period(row, None, None))
        self.assertFalse(overlaps_period(row, date(2027, 1, 9), None))

    def test_invalid_and_reversed_dates(self):
        self.assertTrue(parse_period("2026-02-31", "")[2])
        self.assertTrue(parse_period("2027-01-01", "2026-12-31")[2])
        self.assertEqual(parse_period("2026-12-01", ""), (date(2026, 12, 1), None, ""))

    def test_preserve_filters_and_ignore_untrusted_keys(self):
        query = filter_query({"q": "Đà Nẵng & UI", "position": "2", "date_from": "2026-12-01",
                              "favorites": "1", "next": "https://example.com", "page": "3"}, selected=5)
        self.assertEqual(parse_qs(query), {"q": ["Đà Nẵng & UI"], "position": ["2"],
                         "date_from": ["2026-12-01"], "favorites": ["1"], "selected": ["5"]})
        self.assertNotIn("favorites", filter_query({"favorites": "1"}, favorites=""))
