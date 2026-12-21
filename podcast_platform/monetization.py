"""Sponsors, advertising slots, CPM revenue and invoices."""
from __future__ import annotations

from .models import AdSlot, Sponsor
from .utils import safe_divide
from .validation import (ConflictError, NotFoundError, require_nonempty,
                         validate_choice, validate_email,
                         validate_nonnegative_number, validate_url)

POSITIONS = ("pre-roll", "mid-roll", "post-roll")


def cpm_revenue(impressions: int, cpm_rate: float) -> float:
    """Revenue for impressions at a cost-per-thousand rate."""
    if impressions < 0 or cpm_rate < 0:
        raise ValueError("impressions and cpm_rate must not be negative")
    return round(impressions / 1000 * cpm_rate, 2)


class MonetizationService:
    def __init__(self, currency: str = "USD"):
        self.currency = currency.upper()
        self._sponsors: dict[str, Sponsor] = {}
        self._slots: dict[str, AdSlot] = {}
        self._sponsor_counter = 0
        self._slot_counter = 0

    def create_sponsor(self, name, contact_email="", website_url="",
                       cpm_rate=0.0, budget=0.0, sponsor_id=None) -> Sponsor:
        self._sponsor_counter += 1
        sponsor = Sponsor(
            id=sponsor_id or f"sponsor-{self._sponsor_counter}",
            name=require_nonempty(name, "name", min_length=2, max_length=120),
            contact_email=validate_email(contact_email) if contact_email else "",
            website_url=validate_url(website_url, "website_url", allow_empty=True),
            cpm_rate=validate_nonnegative_number(cpm_rate, "cpm_rate"),
            budget=validate_nonnegative_number(budget, "budget"),
        )
        if sponsor.id in self._sponsors:
            raise ConflictError(f"sponsor id {sponsor.id!r} already exists")
        self._sponsors[sponsor.id] = sponsor
        return sponsor

    def get_sponsor(self, sponsor_id: str) -> Sponsor:
        try:
            return self._sponsors[sponsor_id]
        except KeyError:
            raise NotFoundError(f"sponsor {sponsor_id!r} not found") from None

    def list_sponsors(self, active_only: bool = False) -> list:
        sponsors = list(self._sponsors.values())
        if active_only:
            sponsors = [s for s in sponsors if s.active]
        return sorted(sponsors, key=lambda s: s.name.lower())

    def deactivate_sponsor(self, sponsor_id: str) -> Sponsor:
        sponsor = self.get_sponsor(sponsor_id)
        sponsor.active = False
        return sponsor

    def book_slot(self, episode_id, sponsor_id, position="mid-roll",
                  start_seconds=0, duration_seconds=60) -> AdSlot:
        sponsor = self.get_sponsor(sponsor_id)
        if not sponsor.active:
            raise ConflictError(f"sponsor {sponsor.name} is not active")
        self._slot_counter += 1
        slot = AdSlot(
            id=f"slot-{self._slot_counter}", episode_id=str(episode_id),
            sponsor_id=sponsor_id,
            position=validate_choice(position, POSITIONS, "position"),
            start_seconds=int(validate_nonnegative_number(start_seconds, "start_seconds")),
            duration_seconds=int(validate_nonnegative_number(duration_seconds, "duration_seconds")),
        )
        if slot.duration_seconds <= 0:
            raise ConflictError("ad slot duration must be positive")
        for existing in self._slots.values():
            if existing.overlaps(slot):
                raise ConflictError(
                    f"ad slot overlaps {existing.id} in episode {episode_id}")
        self._slots[slot.id] = slot
        return slot

    def record_impressions(self, slot_id: str, impressions: int) -> AdSlot:
        try:
            slot = self._slots[slot_id]
        except KeyError:
            raise NotFoundError(f"ad slot {slot_id!r} not found") from None
        sponsor = self.get_sponsor(slot.sponsor_id)
        added = int(validate_nonnegative_number(impressions, "impressions"))
        revenue = cpm_revenue(added, sponsor.cpm_rate)
        if sponsor.budget and sponsor.spent + revenue > sponsor.budget:
            raise ConflictError(f"campaign would exceed {sponsor.name} budget")
        slot.impressions += added
        slot.revenue = round(slot.revenue + revenue, 2)
        sponsor.spent = round(sponsor.spent + revenue, 2)
        return slot

    def slots_for_episode(self, episode_id: str) -> list:
        return sorted((s for s in self._slots.values() if s.episode_id == episode_id),
                      key=lambda s: s.start_seconds)

    def slots_for_sponsor(self, sponsor_id: str) -> list:
        self.get_sponsor(sponsor_id)
        return [s for s in self._slots.values() if s.sponsor_id == sponsor_id]

    def total_revenue(self) -> float:
        return round(sum(s.revenue for s in self._slots.values()), 2)

    def revenue_by_sponsor(self) -> dict:
        result = {}
        for sponsor in self.list_sponsors():
            slots = self.slots_for_sponsor(sponsor.id)
            result[sponsor.name] = {
                "sponsor_id": sponsor.id, "slots": len(slots),
                "impressions": sum(s.impressions for s in slots),
                "revenue": round(sum(s.revenue for s in slots), 2),
                "remaining_budget": sponsor.remaining_budget,
            }
        return result

    def effective_cpm(self, sponsor_id: str) -> float:
        slots = self.slots_for_sponsor(sponsor_id)
        impressions = sum(s.impressions for s in slots)
        revenue = sum(s.revenue for s in slots)
        return round(safe_divide(revenue, impressions) * 1000, 2)

    def invoice(self, sponsor_id: str, invoice_number: str = "INV-001") -> dict:
        sponsor = self.get_sponsor(sponsor_id)
        lines = [{"episode_id": s.episode_id, "position": s.position,
                  "impressions": s.impressions, "cpm_rate": sponsor.cpm_rate,
                  "amount": s.revenue} for s in self.slots_for_sponsor(sponsor_id)]
        subtotal = round(sum(line["amount"] for line in lines), 2)
        return {"invoice_number": invoice_number, "sponsor": sponsor.name,
                "contact_email": sponsor.contact_email, "currency": self.currency,
                "lines": lines, "subtotal": subtotal, "total": subtotal}

    def forecast_revenue(self, expected_downloads_per_episode: int,
                         episodes: int, cpm_rate: float, slots_per_episode: int = 2) -> dict:
        impressions = expected_downloads_per_episode * episodes * slots_per_episode
        return {"expected_impressions": impressions,
                "expected_revenue": cpm_revenue(impressions, cpm_rate),
                "currency": self.currency}

    def export(self) -> dict:
        return {"sponsors": [s.to_dict() for s in self.list_sponsors()],
                "slots": [s.to_dict() for s in self._slots.values()]}

    def import_data(self, data: dict) -> None:
        for row in data.get("sponsors", []):
            sponsor = Sponsor.from_dict(row)
            self._sponsors[sponsor.id] = sponsor
        for row in data.get("slots", []):
            slot = AdSlot.from_dict(row)
            self._slots[slot.id] = slot
