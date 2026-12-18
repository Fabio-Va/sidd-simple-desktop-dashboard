import datetime as dt
import unittest
from pathlib import Path
from unittest.mock import patch

from google_calendar import GoogleCalendar


class EventDeletion(unittest.TestCase):
    def setUp(self):
        self.google = GoogleCalendar(Path("unused.json"))
        self.event = {"calendar_id": "test@example.com", "uid": "series@google.com",
                      "original": dt.date(2026, 12, 18), "recurring": True}
        self.parent = {"id": "series", "etag": '"parent"', "start": {"date": "2026-12-11"},
                       "recurrence": ["RRULE:FREQ=WEEKLY;COUNT=4", "EXDATE;VALUE=DATE:20261225"]}
        self.instance = {"id": "series_20261218", "etag": '"instance"',
                         "recurringEventId": "series", "originalStartTime": {"date": "2026-12-18"},
                         "start": {"date": "2026-12-20"}}
        self.base = "https://www.googleapis.com/calendar/v3/calendars/test%40example.com/events"

    def delete(self, following):
        with patch.object(self.google, "session") as session, patch.object(self.google, "request") as request:
            request.side_effect = [{"items": [self.parent]}, {"items": [self.instance]}, None]
            result = self.google.delete(self.event, following)
            current_session = session.return_value.__enter__.return_value
            request.assert_any_call(current_session, "GET", self.base, params={"iCalUID": self.event["uid"]})
            request.assert_any_call(current_session, "GET", self.base + "/series/instances",
                                    params={"originalStart": "2026-12-18"})
            return result, request.call_args_list[2:]

    def test_only_the_selected_occurrence_uses_its_own_id(self):
        result, writes = self.delete(following=False)
        self.assertTrue(result)
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0].args[1:], ("DELETE", self.base + "/series_20261218"))
        self.assertEqual(writes[0].kwargs, {"headers": {"If-Match": '"instance"'}})

    def test_following_trims_at_original_start_even_if_the_occurrence_moved(self):
        result, writes = self.delete(following=True)
        self.assertTrue(result)
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0].args[1:], ("PATCH", self.base + "/series"))
        self.assertEqual(writes[0].kwargs, {
            "headers": {"If-Match": '"parent"'},
            "json": {"recurrence": ["RRULE:FREQ=WEEKLY;UNTIL=20261217", "EXDATE;VALUE=DATE:20261225"]},
        })

    def test_following_from_the_first_occurrence_deletes_the_parent(self):
        self.parent["start"] = self.instance["originalStartTime"]
        result, writes = self.delete(following=True)
        self.assertTrue(result)
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0].args[1:], ("DELETE", self.base + "/series"))

    def test_complex_recurrence_defers_to_browser_without_a_write(self):
        self.parent["recurrence"].append("RDATE;VALUE=DATE:20270101")
        result, writes = self.delete(following=True)
        self.assertFalse(result)
        self.assertEqual(writes, [])
