"""Il mondo di Enigma Lab: stanze, orari e il gestionale delle prenotazioni.

Tutto è in memoria e inventato, preso dalla mail di Marco e dagli appunti dello staff.
Il gestionale è condiviso da tutte le chat: due persone che prenotano insieme vedono
lo stesso calendario (e possono pestarsi i piedi, come nella realtà).
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------- dati fissi

STANZE: dict[str, dict] = {
    "manicomio": {
        "id": "manicomio",
        "nome": "Il Manicomio",
        "genere": "horror",
        "min": 3,
        "max": 6,
        "descrizione": "La più difficile. Sconsigliata sotto i 16 anni (decidono i genitori).",
        "colore": "#873BFF",
    },
    "banca": {
        "id": "banca",
        "nome": "Colpo alla Banca",
        "genere": "rapina",
        "min": 4,
        "max": 8,
        "descrizione": "La preferita per i compleanni.",
        "colore": "#FF7030",
    },
    "biblioteca": {
        "id": "biblioteca",
        "nome": "La Biblioteca Proibita",
        "genere": "fantasy",
        "min": 2,
        "max": 6,
        "descrizione": "Consigliata a chi inizia. Al primo piano, senza ascensore.",
        "colore": "#2F7A4D",
    },
}

ORARI = ["16:30", "18:30", "21:30"]
GIORNI_APERTURA = {2, 3, 4, 5, 6}  # lunedì = 0: si apre da mercoledì a domenica
NOMI_GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
NOMI_MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
             "agosto", "settembre", "ottobre", "novembre", "dicembre"]
PREZZO_A_PERSONA = 25
ORE_ANTICIPO = 24


# ---------------------------------------------------------------- orologio

# Il giorno della lezione: venerdì 4 dicembre 2026, ore 9:30.
# Con ENIGMA_OGGI=reale si usa l'orologio vero; con ENIGMA_OGGI=2026-12-04T09:30 un istante a scelta.
ADESSO_DEMO = datetime(2026, 12, 4, 9, 30)


def adesso() -> datetime:
    valore = os.environ.get("ENIGMA_OGGI", "").strip()
    if valore == "reale":
        return datetime.now().replace(second=0, microsecond=0)
    if valore:
        return datetime.fromisoformat(valore)
    return ADESSO_DEMO


def inizio_partita(giorno: date, ora: str) -> datetime:
    h, m = (int(x) for x in ora.split(":"))
    return datetime(giorno.year, giorno.month, giorno.day, h, m)


def data_estesa(giorno: date) -> str:
    return f"{NOMI_GIORNI[giorno.weekday()]} {giorno.day} {NOMI_MESI[giorno.month - 1]}"


# ---------------------------------------------------------------- gestionale


@dataclass
class Prenotazione:
    codice: str
    stanza: str
    giorno: date
    ora: str
    giocatori: int
    nome: str
    canale: str  # "chat", "telefono", "sito"
    sessione: str | None = None
    creata: datetime = field(default_factory=datetime.now)

    def come_dict(self) -> dict:
        return {
            "codice": self.codice,
            "stanza": STANZE[self.stanza]["nome"],
            "giorno": self.giorno.isoformat(),
            "giorno_esteso": data_estesa(self.giorno),
            "ora": self.ora,
            "giocatori": self.giocatori,
            "nome": self.nome,
            "canale": self.canale,
            "totale_euro": self.giocatori * PREZZO_A_PERSONA,
        }


class Gestionale:
    """Il gestionale di Giulia: tutte le prenotazioni, da chat, telefono e sito."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.prenotazioni: dict[str, Prenotazione] = {}
        self.versione = 0
        self._contatore = 100
        self.carica_esempio()

    def _tocca(self) -> None:
        self.versione += 1

    def nuovo_codice(self) -> str:
        self._contatore += 1
        return f"EL-{self._contatore}"

    def occupato(self, stanza: str, giorno: date, ora: str) -> Prenotazione | None:
        return next((p for p in self.prenotazioni.values()
                     if p.stanza == stanza and p.giorno == giorno and p.ora == ora), None)

    def registra(self, stanza: str, giorno: date, ora: str, giocatori: int, nome: str,
                 canale: str = "chat", sessione: str | None = None) -> Prenotazione:
        with self._lock:
            if self.occupato(stanza, giorno, ora):
                raise ValueError("orario già occupato")
            p = Prenotazione(self.nuovo_codice(), stanza, giorno, ora, giocatori, nome, canale, sessione)
            self.prenotazioni[p.codice] = p
            self._tocca()
            return p

    def sposta(self, codice: str, giorno: date, ora: str) -> Prenotazione:
        with self._lock:
            p = self.prenotazioni[codice]
            altro = self.occupato(p.stanza, giorno, ora)
            if altro and altro.codice != codice:
                raise ValueError("orario già occupato")
            p.giorno, p.ora, p.creata = giorno, ora, datetime.now()
            self._tocca()
            return p

    def disdici(self, codice: str) -> Prenotazione:
        with self._lock:
            p = self.prenotazioni.pop(codice)
            self._tocca()
            return p

    def cerca(self, testo: str) -> list[Prenotazione]:
        t = testo.strip().lower()
        return [p for p in self.prenotazioni.values() if t and (t in p.nome.lower() or t == p.codice.lower())]

    def carica_esempio(self) -> None:
        """Qualche prenotazione già presente, anche dal telefono (nota di Giulia: ci sono tutte)."""
        self.prenotazioni.clear()
        self._contatore = 100
        oggi = adesso().date()
        sabato = oggi + timedelta(days=(5 - oggi.weekday()) % 7)
        domenica = sabato + timedelta(days=1)
        esempi = [
            ("banca", oggi, "18:30", 7, "Compleanno Marta", "sito"),
            ("manicomio", oggi, "21:30", 4, "Ferretti", "telefono"),
            ("biblioteca", sabato, "16:30", 3, "Famiglia Conti", "sito"),
            ("banca", sabato, "18:30", 6, "Rossi", "telefono"),
            ("banca", sabato, "21:30", 8, "Addio al celibato Luca", "sito"),
            ("manicomio", domenica, "18:30", 5, "Bianchi", "telefono"),
            ("biblioteca", domenica, "21:30", 2, "Pierini", "sito"),
        ]
        for stanza, giorno, ora, n, nome, canale in esempi:
            p = Prenotazione(self.nuovo_codice(), stanza, giorno, ora, n, nome, canale,
                             creata=datetime(2000, 1, 1))
            self.prenotazioni[p.codice] = p
        self._tocca()


GESTIONALE = Gestionale()
