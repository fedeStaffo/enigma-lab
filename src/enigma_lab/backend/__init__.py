"""Il confine tra interfaccia e agente.

L'interfaccia non sa chi risponde: chiede a un backend di fare un turno e riceve una
sequenza di passi (richiesta al modello, risposta, chiamata a uno strumento, risultato,
testo finale). Il backend finto e quello ADK + Gemini producono gli stessi passi, quindi
l'interfaccia resta com'è; il modello locale è ancora da collegare.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import AsyncIterator, Protocol

from ..stato import Sessione


@dataclass
class Passo:
    tipo: str  # richiesta_modello, risposta_modello, chiamata_strumento, risultato_strumento, testo, errore
    dati: dict
    durata_ms: int | None = None


class Backend(Protocol):
    chiave: str
    etichetta: str
    pronto: bool

    def turno(self, sessione: Sessione, testo: str) -> AsyncIterator[Passo]: ...


@dataclass
class InfoBackend:
    chiave: str
    etichetta: str
    dettaglio: str
    pronto: bool


# Quelli non pronti si vedono nel menu, ma sono disattivati: servono a discuterne.
DISPONIBILI = [
    InfoBackend("mock", "Mock, senza modello", "Regole scritte a mano: nessuna chiave, nessuna rete.", True),
    InfoBackend("adk-gemini", "ADK + Gemini", "L'agente vero, in aula. Serve GOOGLE_API_KEY.", True),
    InfoBackend("adk-locale", "ADK + modello locale", "Per i compiti a casa: Ollama via LiteLLM, es. qwen3:4b.", False),
]


def crea(chiave: str | None = None) -> Backend:
    chiave = chiave or os.environ.get("ENIGMA_BACKEND", "mock")
    if chiave == "mock":
        from .mock import BackendMock

        return BackendMock()
    if chiave not in _CREATI:  # uno solo per tipo: cambiare backend e tornare indietro non perde le chat
        from .adk import BackendAdk

        _CREATI[chiave] = BackendAdk(chiave)
    return _CREATI[chiave]


_CREATI: dict[str, Backend] = {}
