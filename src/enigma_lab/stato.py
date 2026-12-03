"""Lo stato condiviso dell'app: le chat aperte e la traccia di tutte le chiamate.

È uno solo per tutto il processo: due browser (il proiettore e il portatile di chi presenta)
vedono le stesse chat, lo stesso calendario e la stessa traccia. L'interfaccia guarda il
numero di versione e si ridisegna quando cambia.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

COLORI_CHAT = ["#873BFF", "#FF7030", "#2F7A4D", "#C94BC6", "#2C4553", "#A86A12"]
PERSONE = ["Giulia R.", "Luca", "Famiglia Conti", "Tourist Anna", "Matteo", "Sara"]


@dataclass
class Messaggio:
    ruolo: str  # "utente", "agente", "strumento", "nota"
    testo: str = ""
    nome: str = ""  # per gli strumenti
    argomenti: dict = field(default_factory=dict)
    risultato: dict | None = None
    ora: datetime = field(default_factory=datetime.now)


@dataclass
class Sessione:
    id: str
    persona: str
    colore: str
    messaggi: list[Messaggio] = field(default_factory=list)
    storia: list[dict] = field(default_factory=list)  # i "contents" nel formato di Gemini
    memoria: dict[str, Any] = field(default_factory=dict)  # stato della sessione (in ADK: session.state)
    occupata: bool = False
    turni: int = 0


@dataclass
class Evento:
    id: int
    ora: datetime
    sessione: str
    persona: str
    turno: int
    tipo: str  # richiesta_modello, risposta_modello, chiamata_strumento, risultato_strumento, errore
    titolo: str
    dati: dict
    durata_ms: int | None = None


class Stato:
    def __init__(self) -> None:
        self.sessioni: dict[str, Sessione] = {}
        self.traccia: list[Evento] = []
        self.versione = 0
        self._id_sessione = itertools.count(1)
        self._id_evento = itertools.count(1)
        self.nuova_sessione()

    def tocca(self) -> None:
        self.versione += 1

    def nuova_sessione(self, persona: str | None = None) -> Sessione:
        n = next(self._id_sessione)
        s = Sessione(
            id=f"chat-{n}",
            persona=persona or PERSONE[(n - 1) % len(PERSONE)],
            colore=COLORI_CHAT[(n - 1) % len(COLORI_CHAT)],
        )
        self.sessioni[s.id] = s
        self.tocca()
        return s

    def chiudi_sessione(self, sid: str) -> None:
        self.sessioni.pop(sid, None)
        if not self.sessioni:
            self.nuova_sessione()
        self.tocca()

    def registra(self, sessione: Sessione, tipo: str, titolo: str, dati: dict,
                 durata_ms: int | None = None) -> Evento:
        e = Evento(next(self._id_evento), datetime.now(), sessione.id, sessione.persona,
                   sessione.turni, tipo, titolo, dati, durata_ms)
        self.traccia.append(e)
        self.tocca()
        return e

    def azzera(self) -> None:
        from .dominio import GESTIONALE
        from .strumenti import TICKET_STAFF

        self.sessioni.clear()
        self.traccia.clear()
        TICKET_STAFF.clear()
        GESTIONALE.carica_esempio()
        self._id_sessione = itertools.count(1)
        self.nuova_sessione()


STATO = Stato()


def cronometro() -> float:
    return time.perf_counter()
