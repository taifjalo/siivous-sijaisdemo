"""Customer message drafts. The supervisor sends them; the demo does not send anything."""
from models import to_hhmm


def _sentence(text: str) -> str:
    return text if text.endswith(".") else text + "."


def substitute_message(customer, visit, cleaner, regular_absent: bool, familiar_visits: int) -> str:
    opening = "Vakiosiivoojanne on tänään estynyt. " if regular_absent else ""
    times = "kerran" if familiar_visits == 1 else f"{familiar_visits} kertaa"
    who = f"{cleaner.name}, joka on siivonnut luonanne {times}" if familiar_visits else cleaner.name
    return (f"Hei! {opening}{_sentence(f'Käyntinne klo {to_hhmm(visit.start)} hoitaa {who}')} "
            "Kiitos joustavuudestanne! Ystävällisin terveisin, siivouspalvelu")


def no_substitute_message(customer, visit) -> str:
    return (f"Hei! Valitettavasti emme pysty hoitamaan tämän päivän käyntiänne "
            f"klo {to_hhmm(visit.start)}. Otamme teihin yhteyttä ja sovimme uuden ajan. "
            "Pahoittelemme muutosta. Ystävällisin terveisin, siivouspalvelu")
