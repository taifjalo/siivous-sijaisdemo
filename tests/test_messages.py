"""Message drafts: right situation, clean punctuation, never the reason for the absence."""
from messages import confirmation_message, no_substitute_message, substitute_message
from models import Cleaner, Visit

LEENA = Cleaner(2, "Leena M.", "Pasila", 480, False, frozenset({"home_cleaning"}), frozenset({"fi"}))
VISIT = Visit(1, 1, 1, "2026-11-30", 8 * 60, 180, "home_cleaning", "planned")


def test_substitute_message_names_familiar_cleaner():
    text = substitute_message(VISIT, LEENA, was_regular=True, familiar_visits=3)
    assert text.startswith("Hei! Vakiosiivoojanne on estynyt.")
    assert "30.11. klo 08.00" in text and "3 kertaa." in text
    assert ".." not in substitute_message(VISIT, LEENA, was_regular=False, familiar_visits=0)


def test_new_booking_is_a_confirmation_not_an_apology():
    text = confirmation_message(VISIT, LEENA)
    assert text.startswith("Hei! Vahvistamme siivouskäyntinne 30.11. klo 08.00.")
    assert "joustavuu" not in text and ".." not in text


def test_no_message_mentions_the_reason():
    texts = [substitute_message(VISIT, LEENA, True, 1), no_substitute_message(VISIT), confirmation_message(VISIT, LEENA)]
    assert all("sairas" not in t.lower() for t in texts)
