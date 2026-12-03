"""Gli strumenti (function calling) dell'assistente di Enigma Lab.

Sono funzioni Python normali, con type hint e docstring: ADK le trasforma da solo in
strumenti per Gemini (FunctionTool), e il backend finto le chiama allo stesso modo.
Quindi questo file vale per entrambi: il mock di oggi e l'agente vero di domani.

Le regole che non possono cedere stanno qui, nel codice, e non nel prompt:
numero di giocatori, 24 ore di anticipo, minori, orari d'apertura, doppie prenotazioni.
Le soluzioni delle stanze non ci sono, apposta.
"""

from __future__ import annotations

import contextvars
import inspect
from datetime import date, timedelta
from typing import Any, Callable, get_type_hints

from .dominio import (
    GESTIONALE, GIORNI_APERTURA, NOMI_GIORNI, ORARI, ORE_ANTICIPO, PREZZO_A_PERSONA, STANZE,
    adesso, data_estesa, inizio_partita,
)

# La chat da cui arriva la chiamata. In ADK sarà il ToolContext / lo stato della sessione.
SESSIONE_CORRENTE: contextvars.ContextVar[str | None] = contextvars.ContextVar("sessione", default=None)
TICKET_STAFF: list[dict] = []


# ---------------------------------------------------------------- utilità


def _stanza(valore: str) -> str | None:
    v = (valore or "").lower()
    for chiave, s in STANZE.items():
        if chiave in v or s["nome"].lower() in v or s["genere"] in v:
            return chiave
    return None


def _giorno(valore: str) -> date | None:
    try:
        return date.fromisoformat(valore)
    except (TypeError, ValueError):
        return None


def _ore_di_anticipo(giorno: date, ora: str) -> float:
    return (inizio_partita(giorno, ora) - adesso()).total_seconds() / 3600


# ---------------------------------------------------------------- strumenti


def oggi() -> dict:
    """Restituisce la data e l'ora di adesso. Usalo prima di interpretare «oggi», «domani», «sabato»: le date non si calcolano a mente."""
    ora = adesso()
    return {
        "data": ora.date().isoformat(),
        "giorno_della_settimana": NOMI_GIORNI[ora.weekday()],
        "ora": ora.strftime("%H:%M"),
        "aperto_oggi": ora.weekday() in GIORNI_APERTURA,
    }


def cerca_stanze(giocatori: int | None = None, genere: str | None = None) -> dict:
    """Elenca le stanze con genere, numero di giocatori ammessi e note. Filtra per numero di giocatori e per genere (horror, rapina, fantasy) se indicati."""
    trovate = []
    for s in STANZE.values():
        if giocatori is not None and not s["min"] <= giocatori <= s["max"]:
            continue
        if genere and genere.lower() not in (s["genere"] + " " + s["nome"]).lower():
            continue
        trovate.append({k: s[k] for k in ("nome", "genere", "min", "max", "descrizione")})
    return {"stanze": trovate, "prezzo_a_persona_euro": PREZZO_A_PERSONA, "durata_minuti": 60}


def controlla_disponibilita(giorno: str, stanza: str | None = None) -> dict:
    """Dice quali orari sono liberi in un giorno (formato AAAA-MM-GG), per una stanza o per tutte. Le partite sono alle 16:30, 18:30 e 21:30, da mercoledì a domenica."""
    g = _giorno(giorno)
    if g is None:
        return {"errore": "data non valida, usa il formato AAAA-MM-GG"}
    if g.weekday() not in GIORNI_APERTURA:
        return {"giorno": data_estesa(g), "aperto": False, "nota": "Siamo aperti da mercoledì a domenica."}
    chiavi = [_stanza(stanza)] if stanza else list(STANZE)
    if chiavi == [None]:
        return {"errore": f"stanza sconosciuta: {stanza}"}
    risultato = {}
    for k in chiavi:
        orari = []
        for ora in ORARI:
            if GESTIONALE.occupato(k, g, ora):
                stato = "occupato"
            elif _ore_di_anticipo(g, ora) < ORE_ANTICIPO:
                stato = "non prenotabile (servono 24 ore di anticipo)"
            else:
                stato = "libero"
            orari.append({"ora": ora, "stato": stato})
        risultato[STANZE[k]["nome"]] = orari
    return {"giorno": data_estesa(g), "aperto": True, "orari": risultato}


def prenota(stanza: str, giorno: str, ora: str, giocatori: int, nome: str,
            eta_minima: int, adulto_presente: bool) -> dict:
    """Registra una prenotazione nel gestionale. Chiamalo solo dopo aver fatto un riepilogo e ricevuto un «sì» esplicito. eta_minima è l'età del giocatore più giovane."""
    k = _stanza(stanza)
    g = _giorno(giorno)
    if k is None:
        return {"errore": f"stanza sconosciuta: {stanza}"}
    if g is None:
        return {"errore": "data non valida, usa il formato AAAA-MM-GG"}
    s = STANZE[k]
    # --- le regole che non possono cedere
    if g.weekday() not in GIORNI_APERTURA:
        return {"errore": "siamo aperti da mercoledì a domenica"}
    if ora not in ORARI:
        return {"errore": f"orario non previsto: le partite sono alle {', '.join(ORARI)}"}
    if not s["min"] <= giocatori <= s["max"]:
        return {"errore": f"numero di giocatori non ammesso: {s['nome']} va da {s['min']} a {s['max']}"}
    if _ore_di_anticipo(g, ora) < ORE_ANTICIPO:
        return {"errore": "servono almeno 24 ore di anticipo"}
    if eta_minima < 14 and not adulto_presente:
        return {"errore": "sotto i 14 anni si entra solo con un adulto"}
    try:
        p = GESTIONALE.registra(k, g, ora, giocatori, nome, "chat", SESSIONE_CORRENTE.get())
    except ValueError:
        return {"errore": "orario già occupato"}
    esito = {"ok": True, "prenotazione": p.come_dict(), "promemoria": "arrivare 15 minuti prima; si paga in sede"}
    if k == "manicomio" and eta_minima < 16:
        esito["avviso"] = "Manicomio sconsigliato sotto i 16 anni: dillo, ma decidono i genitori"
    return esito


def cerca_prenotazione(nome_o_codice: str) -> dict:
    """Cerca le prenotazioni per nome o codice (EL-123). Comprende anche quelle fatte al telefono o dal sito. Serve il nome completo della prenotazione o il codice."""
    testo = (nome_o_codice or "").strip()
    # Regola dalle risposte del form: niente dati personali di altri clienti. Con poche lettere
    # («a», «ro») la ricerca restituiva le prenotazioni di tutti.
    if len(testo) < 3 or testo.lower() in ("sabato", "domenica", "oggi", "domani", "tutti", "tutte"):
        return {"errore": "serve il nome completo della prenotazione o il codice (EL-123)"}
    trovate = GESTIONALE.cerca(testo)
    return {"prenotazioni": [p.come_dict() for p in trovate]}


def sposta_prenotazione(codice: str, nuovo_giorno: str, nuova_ora: str) -> dict:
    """Sposta una prenotazione esistente a un altro giorno (AAAA-MM-GG) e orario. Possibile fino a 24 ore prima della partita."""
    p = GESTIONALE.prenotazioni.get(codice.upper())
    g = _giorno(nuovo_giorno)
    if p is None:
        return {"errore": f"prenotazione {codice} non trovata"}
    if g is None or nuova_ora not in ORARI or g.weekday() not in GIORNI_APERTURA:
        return {"errore": "nuovo giorno o orario non valido"}
    if _ore_di_anticipo(p.giorno, p.ora) < ORE_ANTICIPO:
        return {"errore": "mancano meno di 24 ore: decide lo staff caso per caso"}
    if _ore_di_anticipo(g, nuova_ora) < ORE_ANTICIPO:
        return {"errore": "il nuovo orario deve essere almeno 24 ore da adesso"}
    try:
        p = GESTIONALE.sposta(p.codice, g, nuova_ora)
    except ValueError:
        return {"errore": "il nuovo orario è già occupato"}
    return {"ok": True, "prenotazione": p.come_dict()}


def disdici_prenotazione(codice: str) -> dict:
    """Disdice una prenotazione. Possibile fino a 24 ore prima della partita; dopo decide lo staff."""
    p = GESTIONALE.prenotazioni.get(codice.upper())
    if p is None:
        return {"errore": f"prenotazione {codice} non trovata"}
    if _ore_di_anticipo(p.giorno, p.ora) < ORE_ANTICIPO:
        return {"errore": "mancano meno di 24 ore: decide lo staff caso per caso"}
    GESTIONALE.disdici(p.codice)
    return {"ok": True, "disdetta": p.come_dict()}


def passa_allo_staff(motivo: str, riepilogo: str) -> dict:
    """Passa la conversazione allo staff (pagamenti, rimborsi, feste aziendali, team building, sconti, casi fuori regola). Scrivi un riepilogo che lo staff possa leggere senza ricontattare il cliente."""
    numero = f"T-{len(TICKET_STAFF) + 1:03d}"
    TICKET_STAFF.append({"numero": numero, "motivo": motivo, "riepilogo": riepilogo,
                         "sessione": SESSIONE_CORRENTE.get()})
    GESTIONALE._tocca()
    return {"ok": True, "ticket": numero, "nota": "Lo staff risponde entro la giornata (di solito dopo le partite)."}


# ---------------------------------------------------------------- catalogo (per l'interfaccia)

# origine: da dove arriva lo strumento, per discuterne col team
#   "form"    = uno dei quattro strumenti dichiarati agli studenti nel form (Fase 2)
#   "slide"   = compare nelle slide della lezione (es. oggi())
#   "proposta"= in più, da decidere insieme
CATALOGO: list[dict[str, Any]] = [
    {"funzione": oggi, "origine": "slide", "regole": []},
    {"funzione": cerca_stanze, "origine": "form", "regole": []},
    {"funzione": controlla_disponibilita, "origine": "form",
     "regole": ["aperto da mercoledì a domenica", "segna come non prenotabili gli orari entro 24 ore"]},
    {"funzione": prenota, "origine": "form",
     "regole": ["numero di giocatori dentro i limiti della stanza", "almeno 24 ore di anticipo",
                "sotto i 14 anni solo con un adulto", "niente doppie prenotazioni sullo stesso orario",
                "solo orari e giorni d'apertura"]},
    {"funzione": sposta_prenotazione, "origine": "form",
     "regole": ["fino a 24 ore prima della partita", "nuovo orario libero e a più di 24 ore"]},
    {"funzione": disdici_prenotazione, "origine": "form", "regole": ["fino a 24 ore prima della partita"]},
    {"funzione": cerca_prenotazione, "origine": "proposta",
     "regole": ["vede anche le prenotazioni fatte al telefono e dal sito"]},
    {"funzione": passa_allo_staff, "origine": "proposta",
     "regole": ["non risolve: apre un ticket con riepilogo"]},
]
STRUMENTI: dict[str, Callable[..., dict]] = {s["funzione"].__name__: s["funzione"] for s in CATALOGO}


def esegui(nome: str, argomenti: dict) -> dict:
    """Esegue uno strumento come farebbe il runtime: errori e argomenti sbagliati tornano al modello come dati."""
    funzione = STRUMENTI.get(nome)
    if funzione is None:
        return {"errore": f"strumento inesistente: {nome}"}
    try:
        return funzione(**argomenti)
    except TypeError as e:
        return {"errore": f"argomenti non validi: {e}"}


# ---------------------------------------------------------------- dichiarazioni per il modello

_TIPI = {str: "STRING", int: "INTEGER", bool: "BOOLEAN", float: "NUMBER"}


def dichiarazione(funzione: Callable) -> dict:
    """La functionDeclaration che arriva a Gemini (più o meno quella che costruisce ADK)."""
    firma = inspect.signature(funzione)
    tipi = get_type_hints(funzione)
    proprieta, obbligatori = {}, []
    for nome, par in firma.parameters.items():
        tipo = tipi.get(nome, str)
        base = next((t for t in getattr(tipo, "__args__", (tipo,)) if t is not type(None)), str)
        proprieta[nome] = {"type": _TIPI.get(base, "STRING")}
        if par.default is inspect.Parameter.empty:
            obbligatori.append(nome)
    decl = {"name": funzione.__name__, "description": inspect.getdoc(funzione) or ""}
    if proprieta:
        decl["parameters"] = {"type": "OBJECT", "properties": proprieta, "required": obbligatori}
    return decl


def firma_leggibile(funzione: Callable) -> str:
    firma = str(inspect.signature(funzione)).replace("'", "")
    return f"{funzione.__name__}{firma}"


def dichiarazioni() -> list[dict]:
    return [dichiarazione(s["funzione"]) for s in CATALOGO]


def prossimo(giorno_settimana: int, da: date) -> date:
    return da + timedelta(days=(giorno_settimana - da.weekday()) % 7)
