"""Domain objects and Finnish labels shown in the UI."""
from dataclasses import dataclass, field

SERVICE_LABELS = {
    "home_cleaning": "kotisiivous",
    "window_cleaning": "ikkunanpesu",
    "move_out_cleaning": "muuttosiivous",
}
LANGUAGE_LABELS = {"fi": "suomi", "sv": "ruotsi", "en": "englanti", "ru": "venäjä", "ar": "arabia"}
PET_LABELS = {"none": "ei lemmikkejä", "cat": "kissa", "dog": "koira", "rabbit": "kani", "other": "muu lemmikki"}
OFFER_STATUS_LABELS = {
    "open": "odottaa vastausta",
    "accepted": "otti käynnin",
    "declined": "ei voi ottaa",
    "expired": "ei vastannut ajoissa",
    "cancelled": "peruttu",
}
ACTION_LABELS = {
    "assigned": "Uusi tilaus jaettu",
    "substitute_chosen": "Työnjohtaja valitsi sijaisen",
    "offer_accepted": "Siivooja otti tarjouksen",
    "offered": "Tarjous lähetetty",
    "rescheduled": "Siirretään toiseen päivään",
    "call_customer": "Asiakkaalle soitetaan",
}
ACCESS_LABELS = {
    "door_code": "ovikoodi",
    "key_at_office": "avain toimistolla",
    "key_with_regular_cleaner": "avain vakiosiivoojalla",
    "customer_home": "asiakas kotona",
}


def to_minutes(hhmm: str) -> int:
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


def to_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def format_duration(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest} min" if rest else f"{hours} h"


@dataclass(frozen=True)
class Cleaner:
    id: int
    name: str
    area: str
    max_minutes_per_day: int
    no_pet_homes: bool
    skills: frozenset = field(default_factory=frozenset)
    languages: frozenset = field(default_factory=frozenset)


@dataclass(frozen=True)
class Customer:
    id: int
    name: str
    area: str
    pets: str
    language: str
    access: str
    regular_cleaner_id: int | None
    blocked_cleaner_ids: frozenset = field(default_factory=frozenset)


@dataclass(frozen=True)
class Visit:
    id: int
    customer_id: int
    cleaner_id: int | None
    date: str
    start: int          # minutes from midnight
    duration_min: int
    service: str
    status: str

    @property
    def end(self) -> int:
        return self.start + self.duration_min


@dataclass(frozen=True)
class Offer:
    id: int
    visit_id: int
    cleaner_id: int
    round: int
    status: str         # open, accepted, declined, expired or cancelled
    sent_at: str        # 'YYYY-MM-DD HH:MM:SS'
    expires_at: str
