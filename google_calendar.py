"""Google Calendar write access, separate from the read-only iCal subscription."""

import datetime as dt
from urllib.parse import quote
from zoneinfo import ZoneInfo

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import AuthorizedSession
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPE = "https://www.googleapis.com/auth/calendar.events"
API = "https://www.googleapis.com/calendar/v3"


class EventUnavailable(Exception):
    """The feed entry could not be matched to a live Calendar API event."""


def original_start(value):
    if "dateTime" in value:
        start = dt.datetime.fromisoformat(value["dateTime"].replace("Z", "+00:00"))
        return start if start.tzinfo else start.replace(tzinfo=ZoneInfo(value["timeZone"]))
    return dt.date.fromisoformat(value["date"])


def cut_recurrence(recurrence, cutoff):
    """Trim a Google RRULE at the selected occurrence's original start."""
    rules = [line for line in recurrence if line.startswith("RRULE:")]
    if len(rules) != 1 or any(not line.startswith(("RRULE:", "EXDATE")) for line in recurrence):
        return None  # Let Google Calendar handle more complex recurrence sets in the browser.
    before = cutoff - (dt.timedelta(seconds=1) if isinstance(cutoff, dt.datetime) else dt.timedelta(days=1))
    if isinstance(before, dt.datetime):
        until = before.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    else:
        until = before.strftime("%Y%m%d")
    parts = rules[0].removeprefix("RRULE:").split(";")
    until = min([until] + [part.removeprefix("UNTIL=") for part in parts if part.startswith("UNTIL=")])
    parts = [part for part in parts if not part.startswith(("COUNT=", "UNTIL="))]
    return ["RRULE:" + ";".join(parts + ["UNTIL=" + until]) if line == rules[0] else line
            for line in recurrence]


class GoogleCalendar:
    def __init__(self, client_file):
        self.client_file = client_file
        self.credentials = {}

    def session(self, account):
        if account not in self.credentials:
            flow = InstalledAppFlow.from_client_secrets_file(str(self.client_file), scopes=[SCOPE])
            self.credentials[account] = flow.run_local_server(
                host="127.0.0.1", port=0, timeout_seconds=120,
                success_message="Autorizzazione ricevuta. Puoi tornare a SiDD. / You can return to SiDD.",
                login_hint=account, prompt="select_account",
            )
        return AuthorizedSession(self.credentials[account], refresh_timeout=20)

    @staticmethod
    def request(session, method, url, **kwargs):
        response = session.request(method, url, timeout=20, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else None

    def items(self, session, url, **params):
        while True:
            page = self.request(session, "GET", url, params=params)
            yield from page.get("items", [])
            if not page.get("nextPageToken"):
                return
            params["pageToken"] = page["nextPageToken"]

    def find_event(self, session, base, event):
        matches = [item for item in self.items(session, base, iCalUID=event["uid"])
                   if not item.get("recurringEventId") and item.get("status") != "cancelled"]
        if len(matches) != 1:
            raise EventUnavailable
        parent = matches[0]
        if not parent.get("recurrence"):
            if event["recurring"]:
                raise EventUnavailable
            return parent, parent
        if not event["recurring"]:
            raise EventUnavailable
        instances = f"{base}/{quote(parent['id'], safe='')}/instances"
        target = event["original"]
        for item in self.items(session, instances, originalStart=target.isoformat()):
            if item.get("status") != "cancelled" and original_start(item["originalStartTime"]) == target:
                return item, parent
        raise EventUnavailable

    def delete(self, event, following):
        """Return False when the provider's browser is needed for the recurrence."""
        calendar = event["calendar_id"]
        base = f"{API}/calendars/{quote(calendar, safe='')}/events"
        account = calendar if "@" in calendar and not calendar.endswith(".google.com") else None
        try:
            with self.session(account) as session:
                instance, parent = self.find_event(session, base, event)
                target, method, body = instance, "DELETE", {}
                if following:
                    cutoff = original_start(instance["originalStartTime"])
                    recurrence = cut_recurrence(parent["recurrence"], cutoff)
                    if recurrence is None:
                        return False
                    target = parent
                    if original_start(parent["start"]) < cutoff:
                        method, body = "PATCH", {"json": {"recurrence": recurrence}}
                url = f"{base}/{quote(target['id'], safe='')}"
                self.request(session, method, url, headers={"If-Match": target["etag"]}, **body)
                return True
        except RefreshError:
            self.credentials.pop(account, None)
            raise
