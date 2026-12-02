"""Message drafts in Finnish. The demo shows them but does not send anything."""
from datetime import date

from models import PET_LABELS, SERVICE_LABELS, format_duration, to_hhmm

SIGNATURE = "Ystävällisin terveisin, siivouspalvelu"


def _when(visit) -> str:
    day = date.fromisoformat(visit.date)
    return f"{day.day}.{day.month}. klo {to_hhmm(visit.start).replace(':', '.')}"


def _sentence(text: str) -> str:
    """End with exactly one period, also when the text ends with a name like 'Leena M.'."""
    return text if text.endswith(".") else text + "."


def confirmation_message(visit, cleaner) -> str:
    """New booking: confirm the time and the cleaner."""
    return (f"Hei! Vahvistamme siivouskäyntinne {_when(visit)}. "
            f"{_sentence('Käynnin hoitaa ' + cleaner.name)} {SIGNATURE}")


def substitute_message(visit, cleaner, was_regular: bool, familiar_visits: int) -> str:
    """Changed cleaner. The reason for the absence is never mentioned."""
    first = "Vakiosiivoojanne" if was_regular else "Sovittu siivoojanne"
    who = cleaner.name
    if familiar_visits:
        who += ", joka on siivonnut luonanne " + ("kerran" if familiar_visits == 1 else f"{familiar_visits} kertaa")
    return (f"Hei! {first} on estynyt. {_sentence(f'Käyntinne {_when(visit)} hoitaa tällä kertaa {who}')} "
            f"Pahoittelemme muutosta ja kiitämme joustavuudestanne! {SIGNATURE}")


def no_substitute_message(visit) -> str:
    return (f"Hei! Valitettavasti emme pysty hoitamaan käyntiänne {_when(visit)}. "
            f"Otamme teihin yhteyttä ja sovimme uuden ajan. Pahoittelemme muutosta. {SIGNATURE}")


def offer_message(visit, customer, answer_by: str) -> str:
    """Notification to a cleaner about an offered visit. Only what is needed to decide:
    no customer name or access details before the cleaner has accepted."""
    end = to_hhmm(visit.end).replace(":", ".")
    return (f"Uusi käyntitarjous: {_when(visit)}–{end}, {customer.area}, {SERVICE_LABELS[visit.service]} "
            f"({format_duration(visit.duration_min)}), {PET_LABELS[customer.pets]}. "
            f"Vastaa sovelluksessa klo {answer_by.replace(':', '.')} mennessä. Voit myös kieltäytyä syytä kertomatta.")
