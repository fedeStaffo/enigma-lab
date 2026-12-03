"""«Sotto il cofano»: cosa è diventato il testo degli studenti.

Legge `istruzioni/cofano.json`, che scrive il comando «genera comportamento» (vedi docs/genera-comportamento.md)
dopo aver condensato le risposte del form. La pagina /cofano lo disegna e si ridisegna quando il file cambia.

Formato del file (tutto in italiano, tutto testo semplice):

    {
      "titolo": "Il Custode",                  # nome dell'agente
      "fonte": "esempio",                     # "esempio" | "form" | "identikit": cosa c'è dentro
      "generato_il": "2026-12-04T10:40",
      "risposte": 37,                         # quante risposte del form sono state lette
      "modifiche": [
        {
          "id": "minori",                     # univoco, minuscolo
          "sezione": "limiti",                # "visione" | "capacita" | "limiti"
          "diventa": "codice",                # "prompt" | "codice" | "architettura" | "umano"
          "titolo": "Sotto i 14 anni solo con un adulto",
          "voci": 11,                         # quante risposte lo dicono
          "citazioni": ["i bambini piccoli non da soli!!", "..."],   # 1-3 frasi vere degli studenti, brevi
          "perche": "Una frase sola: perché è stata messa lì.",
          "file": "strumenti.py · prenota()",  # dove cambia qualcosa (vuoto per «umano»)
          "prima": "...codice o testo prima...",  # facoltativo: senza, la modifica è solo un'aggiunta
          "dopo": "...codice o testo dopo...",    # facoltativo per «umano»
          "linguaggio": "python",             # "python" | "markdown" | "json"
          "rischio": "alto",                  # "alto" | "medio" | "basso": quanto fa male se è sbagliata
          "verifica": ["Cosa deve controllare chi firma", "..."]     # 2-4 punti
        }
      ]
    }

Regole per chi lo genera:
- 6-9 modifiche, solo quelle importanti. Almeno una per sezione.
- «prompt» = resta testo; «codice» = una regola che non deve cedere; «architettura» = cambia la forma del sistema
  (uno strumento in più, un dato tolto, un passaggio di mano); «umano» = l'AI non decide, resta a una persona.
- Le citazioni sono degli studenti, non riscritte.

Controllo del file: `uv run python -m enigma_lab.cofano [percorso]`.
"""

from __future__ import annotations

import difflib
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

PERCORSO = Path(os.environ.get("ENIGMA_COFANO", Path(__file__).parent / "istruzioni" / "cofano.json"))

SEZIONI = {
    "visione": ("Visione del mondo", "Fase 1"),
    "capacita": ("Cosa sa fare", "Fase 2"),
    "limiti": ("Limiti e regole", "Fase 3"),
}
DESTINAZIONI = {
    "prompt": ("Resta testo", "nel prompt di sistema", "Il modello lo legge. Può sbagliare o farsi convincere."),
    "codice": ("Diventa codice", "una regola che non cede", "Il modello non può aggirarla: la controlla il programma."),
    "architettura": ("Cambia l'architettura", "la forma del sistema", "Uno strumento in più, un dato tolto, un passaggio di mano."),
    "umano": ("Resta a un umano", "l'AI non decide", "Manca un'informazione o c'è un conflitto: decide una persona."),
}
RISCHI = ("alto", "medio", "basso")


@dataclass
class Modifica:
    id: str
    sezione: str
    diventa: str
    titolo: str
    voci: int = 0
    citazioni: list[str] = field(default_factory=list)
    perche: str = ""
    file: str = ""
    prima: str = ""
    dopo: str = ""
    linguaggio: str = "python"
    rischio: str = "medio"
    verifica: list[str] = field(default_factory=list)

    def righe_diff(self) -> list[tuple[str, str]]:
        """Il diff riga per riga: ("+", riga) aggiunta, ("-", riga) tolta, (" ", riga) uguale, ("@", "…") salto."""
        prima, dopo = self.prima.splitlines(), self.dopo.splitlines()
        if not prima:
            return [("+", r) for r in dopo]
        righe: list[tuple[str, str]] = []
        for gruppo in difflib.SequenceMatcher(None, prima, dopo).get_grouped_opcodes(2):
            if righe:
                righe.append(("@", "…"))
            for op, i1, i2, j1, j2 in gruppo:
                if op == "equal":
                    righe += [(" ", r) for r in prima[i1:i2]]
                else:
                    righe += [("-", r) for r in prima[i1:i2]]
                    righe += [("+", r) for r in dopo[j1:j2]]
        return righe

    def conteggio(self) -> tuple[int, int]:
        """Righe aggiunte e tolte."""
        r = self.righe_diff()
        return sum(t == "+" for t, _ in r), sum(t == "-" for t, _ in r)


@dataclass
class Cofano:
    titolo: str = ""
    fonte: str = "esempio"
    generato_il: str = ""
    risposte: int = 0
    modifiche: list[Modifica] = field(default_factory=list)
    errori: list[str] = field(default_factory=list)

    def per(self, sezione: str, diventa: str) -> list[Modifica]:
        return [m for m in self.modifiche if m.sezione == sezione and m.diventa == diventa]


def _valida(dati: dict) -> tuple[list[Modifica], list[str]]:
    errori, modifiche, visti = [], [], set()
    campi = set(Modifica.__dataclass_fields__)
    for i, voce in enumerate(dati.get("modifiche", [])):
        dove = f"modifiche[{i}]"
        if not isinstance(voce, dict):
            errori.append(f"{dove}: non è un oggetto")
            continue
        sconosciuti = set(voce) - campi
        if sconosciuti:
            errori.append(f"{dove}: campi sconosciuti {sorted(sconosciuti)}")
        for obbl in ("id", "sezione", "diventa", "titolo"):
            if not voce.get(obbl):
                errori.append(f"{dove}: manca «{obbl}»")
        if voce.get("sezione") not in SEZIONI:
            errori.append(f"{dove}: sezione «{voce.get('sezione')}» non è tra {list(SEZIONI)}")
            continue
        if voce.get("diventa") not in DESTINAZIONI:
            errori.append(f"{dove}: diventa «{voce.get('diventa')}» non è tra {list(DESTINAZIONI)}")
            continue
        if voce.get("rischio", "medio") not in RISCHI:
            errori.append(f"{dove}: rischio «{voce.get('rischio')}» non è tra {list(RISCHI)}")
        if voce.get("id") in visti:
            errori.append(f"{dove}: id «{voce.get('id')}» ripetuto")
        visti.add(voce.get("id"))
        if voce.get("diventa") != "umano" and not voce.get("dopo"):
            errori.append(f"{dove}: manca «dopo» (cosa cambia)")
        modifiche.append(Modifica(**{k: v for k, v in voce.items() if k in campi}))
    if not modifiche:
        errori.append("nessuna modifica valida")
    return modifiche, errori


def carica(percorso: Path | str = PERCORSO) -> Cofano:
    """Legge il file. Non solleva mai: gli errori finiscono in `errori` e la pagina li mostra."""
    percorso = Path(percorso)
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Cofano(errori=[f"file non trovato: {percorso}"])
    except json.JSONDecodeError as e:
        return Cofano(errori=[f"JSON non valido in {percorso.name}: {e}"])
    modifiche, errori = _valida(dati)
    return Cofano(titolo=dati.get("titolo", ""), fonte=dati.get("fonte", "esempio"),
                  generato_il=dati.get("generato_il", ""), risposte=int(dati.get("risposte", 0) or 0),
                  modifiche=modifiche, errori=errori)


def versione(percorso: Path | str = PERCORSO) -> float:
    """Per accorgersi che il file è stato rigenerato."""
    try:
        return Path(percorso).stat().st_mtime
    except FileNotFoundError:
        return 0.0


# Le firme: chi ha rivisto cosa. In memoria, condivise da tutti i browser aperti (come le chat).
FIRME: dict[str, str] = {}


def main(argv: list[str]) -> int:
    c = carica(argv[0] if argv else PERCORSO)
    print(f"{c.titolo or '(senza nome)'} · fonte {c.fonte} · {c.risposte} risposte · {len(c.modifiche)} modifiche")
    for s in SEZIONI:
        riga = [f"{DESTINAZIONI[d][0]}: {len(c.per(s, d))}" for d in DESTINAZIONI]
        print(f"  {SEZIONI[s][0]:<20} " + " · ".join(riga))
    for e in c.errori:
        print("  ERRORE", e)
    return 1 if c.errori else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
