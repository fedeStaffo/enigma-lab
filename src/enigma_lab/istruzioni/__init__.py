"""Le istruzioni dell'agente: le sette sezioni dell'identikit, in Markdown, che diventano il prompt di sistema.

Tre sezioni vengono dagli studenti (le tre fasi del form, condensate da un assistente AI), quattro le scriviamo noi
(i file 0_*.md). L'ordine è quello dell'identikit. Niente «punti aperti»: dove la mail
si contraddice valgono il Perimetro operativo e il codice.
I file .md sono la versione di partenza; dall'interfaccia si possono modificare in memoria
(per provare al volo) e salvare su disco.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

CARTELLA = Path(__file__).parent


@dataclass
class Sezione:
    chiave: str
    titolo: str
    fonte: str  # chi la scrive
    file: str
    testo: str = ""

    def carica(self) -> None:
        self.testo = (CARTELLA / self.file).read_text(encoding="utf-8").strip()

    def salva(self) -> None:
        (CARTELLA / self.file).write_text(self.testo.strip() + "\n", encoding="utf-8")


SEZIONI: list[Sezione] = [
    Sezione("identita", "Identità e ruolo", "Noi", "0_identita.md"),
    Sezione("visione", "Visione del mondo", "Fase 1 · studenti", "1_visione_del_mondo.md"),
    Sezione("perimetro", "Perimetro operativo", "Noi", "0_perimetro_operativo.md"),
    Sezione("capacita", "Cosa sa fare", "Fase 2 · studenti", "2_cosa_sa_fare.md"),
    Sezione("conosce", "Cosa conosce", "Noi", "0_cosa_conosce.md"),
    Sezione("utilizza", "Cosa utilizza", "Noi", "0_cosa_utilizza.md"),
    Sezione("limiti", "Limiti, regole e guardrail", "Fase 3 · studenti", "3_limiti_regole.md"),
]
for _s in SEZIONI:
    _s.carica()


def sezione(chiave: str) -> Sezione:
    return next(s for s in SEZIONI if s.chiave == chiave)


def prompt_di_sistema() -> str:
    """Il prompt che arriva al modello: le sezioni in fila, con un titolo ciascuna."""
    return "\n\n".join(f"## {s.titolo}\n{s.testo}" for s in SEZIONI)


def nome_agente() -> str:
    """Il nome scelto tra le proposte del form: è nella prima riga di Identità e ruolo («Ti chiami **…**»)."""
    trovato = re.search(r"Ti chiami \*\*(.+?)\*\*", sezione("identita").testo)
    nome = trovato.group(1).strip() if trovato else "l'assistente"
    return nome[:1].upper() + nome[1:]
