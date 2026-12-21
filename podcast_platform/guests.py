"""Guest booking service: prospects, invitations and availability."""
from __future__ import annotations

from .models import Guest, GuestStatus
from .utils import parse_date
from .validation import (ConflictError, NotFoundError, require_nonempty,
                         validate_email, validate_rating, validate_tags,
                         validate_url)


class GuestService:
    def __init__(self):
        self._guests: dict[str, Guest] = {}
        self._counter = 0

    def _next_id(self) -> str:
        self._counter += 1
        while f"guest-{self._counter}" in self._guests:
            self._counter += 1
        return f"guest-{self._counter}"

    def create_guest(self, name, email="", bio="", expertise=None,
                     website_url="", available_dates=None, notes="",
                     guest_id=None) -> Guest:
        email = validate_email(email) if email else ""
        if email and any(g.email == email for g in self._guests.values()):
            raise ConflictError(f"guest with email {email} already exists")
        guest = Guest(
            id=guest_id or self._next_id(),
            name=require_nonempty(name, "name", min_length=2, max_length=120),
            email=email, bio=str(bio or "").strip(),
            expertise=validate_tags(expertise, field="expertise"),
            website_url=validate_url(website_url, "website_url", allow_empty=True),
            available_dates=[parse_date(d).isoformat() for d in (available_dates or [])],
            notes=str(notes or ""),
        )
        if guest.id in self._guests:
            raise ConflictError(f"guest id {guest.id!r} already exists")
        self._guests[guest.id] = guest
        return guest

    def get_guest(self, guest_id: str) -> Guest:
        try:
            return self._guests[guest_id]
        except KeyError:
            raise NotFoundError(f"guest {guest_id!r} not found") from None

    def list_guests(self, status=None) -> list:
        guests = list(self._guests.values())
        if status:
            guests = [g for g in guests if g.status == str(status).lower()]
        return sorted(guests, key=lambda g: g.name.lower())

    def _set_status(self, guest_id: str, status: GuestStatus) -> Guest:
        guest = self.get_guest(guest_id)
        guest.status = status.value
        return guest

    def invite(self, guest_id: str) -> Guest:
        guest = self.get_guest(guest_id)
        if not guest.email:
            raise ConflictError("cannot invite a guest without an email address")
        return self._set_status(guest_id, GuestStatus.INVITED)

    def confirm(self, guest_id: str, episode_id=None) -> Guest:
        guest = self._set_status(guest_id, GuestStatus.CONFIRMED)
        if episode_id and episode_id not in guest.episode_ids:
            guest.episode_ids.append(episode_id)
        return guest

    def decline(self, guest_id: str) -> Guest:
        return self._set_status(guest_id, GuestStatus.DECLINED)

    def mark_recorded(self, guest_id: str, rating=None) -> Guest:
        guest = self._set_status(guest_id, GuestStatus.RECORDED)
        if rating is not None:
            guest.rating = validate_rating(rating)
        return guest

    def search_by_expertise(self, topic: str) -> list:
        needle = str(topic).strip().lower().replace(" ", "-")
        return [g for g in self.list_guests()
                if any(needle in area for area in g.expertise)
                or needle in g.bio.lower() or needle in g.name.lower()]

    def available_on(self, day) -> list:
        iso = parse_date(day).isoformat()
        return [g for g in self.list_guests() if iso in g.available_dates
                and g.status != GuestStatus.DECLINED.value]

    def add_availability(self, guest_id: str, dates) -> Guest:
        guest = self.get_guest(guest_id)
        for day in dates:
            iso = parse_date(day).isoformat()
            if iso not in guest.available_dates:
                guest.available_dates.append(iso)
        guest.available_dates.sort()
        return guest

    def top_rated(self, limit: int = 5) -> list:
        rated = [g for g in self._guests.values() if g.rating > 0]
        return sorted(rated, key=lambda g: g.rating, reverse=True)[:limit]

    def invitation_email(self, guest_id: str, show_title: str, recording_date: str) -> dict:
        guest = self.get_guest(guest_id)
        if not guest.email:
            raise ConflictError("guest has no email address")
        body = (
            f"Hello {guest.name},\n\n"
            f"We would love to feature you on {show_title}. "
            f"Would you be available to record on {recording_date}? "
            f"Your background in {', '.join(guest.expertise) or 'your field'} "
            f"would be a great fit for our audience.\n\n"
            f"Best regards,\nThe {show_title} production team"
        )
        return {"to": guest.email, "subject": f"Invitation to appear on {show_title}",
                "body": body}

    def count(self) -> int:
        return len(self._guests)

    def export(self) -> list:
        return [g.to_dict() for g in self.list_guests()]

    def import_guests(self, rows: list) -> int:
        for row in rows:
            guest = Guest.from_dict(row)
            self._guests[guest.id] = guest
        return len(rows)
