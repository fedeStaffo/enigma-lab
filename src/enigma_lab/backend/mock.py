"""Backend finto: nessun modello, solo regole scritte a mano sulle parole chiave.

Fa finta di essere Gemini: produce le stesse richieste e risposte (functionCall,
functionResponse, testo) che si vedranno con il modello vero, e chiama gli strumenti
veri, quindi il calendario si riempie davvero. È volutamente un po' ingenuo: per esempio
propone di prenotare 12 persone al Manicomio, e lì è il codice dello strumento a dire no.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from datetime import date, timedelta
from typing import AsyncIterator, Generator

from ..dominio import NOMI_GIORNI, ORARI, PREZZO_A_PERSONA, STANZE, data_estesa
from ..istruzioni import prompt_di_sistema
from ..stato import Sessione, cronometro
from ..strumenti import SESSIONE_CORRENTE, dichiarazioni, esegui
from . import Passo

MODELLO_FINTO = "mock-custode-0"
NUMERI = {"uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7,
          "otto": 8, "nove": 9, "dieci": 10, "undici": 11, "dodici": 12, "tredici": 13, "quindici": 15}

# Un piano è un generatore: produce chiamate a strumenti (nome, argomenti), riceve i
# risultati, e alla fine restituisce il testo per l'utente.
Piano = Generator[tuple[str, dict], dict, str]


# ---------------------------------------------------------------- lettura della frase


def _numero(token: str) -> int | None:
    return int(token) if token.isdigit() else NUMERI.get(token)


def estrai(testo: str, oggi: date) -> dict:
    t = testo.lower()
    e: dict = {}
    for chiave, s in STANZE.items():
        if chiave in t or s["genere"] in t or s["nome"].lower() in t:
            e["stanza"] = chiave
    if "paura" in t or "spaventos" in t:
        e.setdefault("stanza", "manicomio")
    if "più difficile" in t or "piu difficile" in t:
        e["difficile"] = True

    m = re.search(r"\b(?:siamo in|siamo|per|in)\s+(\d+|\w+)(?:\s+(?:persone|giocatori|amici|ragazzi))?", t)
    m2 = re.search(r"(\d+|\w+)\s+(?:persone|giocatori|amici|ragazzi)", t)
    for mm in (m2, m):
        if mm and _numero(mm.group(1)) and _numero(mm.group(1)) < 30:
            e["giocatori"] = _numero(mm.group(1))
            break

    eta = re.search(r"(\d+|\w+)\s+anni", t)
    if eta and _numero(eta.group(1)):
        e["eta_minima"] = _numero(eta.group(1))
    if any(p in t for p in ("genitore", "adulto", "papà", "mamma", "con me")):
        e["adulto"] = True

    if "stasera" in t or "oggi" in t:
        e["giorno"] = oggi
    elif "dopodomani" in t:
        e["giorno"] = oggi + timedelta(days=2)
    elif "domani" in t:
        e["giorno"] = oggi + timedelta(days=1)
    else:
        for i, nome in enumerate(NOMI_GIORNI):
            radice = nome[:-1] if nome.endswith("ì") else nome
            if re.search(rf"\b{radice}", t):
                e["giorno"] = oggi + timedelta(days=(i - oggi.weekday()) % 7)
        d = re.search(r"\b(\d{1,2})/(\d{1,2})\b", t)
        if d and 1 <= int(d.group(2)) <= 12 and 1 <= int(d.group(1)) <= 31:
            try:
                e["giorno"] = date(oggi.year + (int(d.group(2)) < oggi.month), int(d.group(2)), int(d.group(1)))
            except ValueError:
                pass

    o = re.search(r"(?:alle|ore|per le)\s*(1[5-9]|2[0-3])\b|\b(1[5-9]|2[0-3])[:.](?:00|30)\b", t)
    if o:
        h = o.group(1) or o.group(2)
        e["ora"] = {"15": "16:30", "16": "16:30", "17": "16:30", "18": "18:30", "19": "18:30"}.get(h, "21:30")
    elif "dopo cena" in t or "stasera" in t or "sera" in t:
        e["ora"] = "21:30"
    elif "pomeriggio" in t:
        e["ora"] = "16:30"
    elif "aperitivo" in t or "prima di cena" in t:
        e["ora"] = "18:30"

    c = re.search(r"\bel-?(\d{3})\b", t)
    if c:
        e["codice"] = f"EL-{c.group(1)}"
    n = re.search(r"(?:[Aa] nome(?: di)?|[Mm]i chiamo)\s+(\w[\w']+)", testo) or re.search(r"\b[Ss]ono\s+([A-ZÀ-Ü][\w']+)", testo)
    if n and n.group(1).lower() not in ("il", "lo", "la", "un", "una", "in", "io"):
        e["nome"] = n.group(1).capitalize()
    return e


def contiene(t: str, *parole: str) -> bool:
    return any(p in t for p in parole)


# ---------------------------------------------------------------- piani


def piano(testo: str, mem: dict, persona: str) -> Piano:
    t = testo.lower()
    data_oggi = yield ("oggi", {}) if mem.get("oggi") is None else ("", {})
    if data_oggi:
        mem["oggi"] = data_oggi["data"]
    oggi = date.fromisoformat(mem["oggi"])
    e = estrai(testo, oggi)
    if "nome" in e:
        mem["nome"] = e["nome"]
        if mem.get("chiede_nome"):  # ripresa: la domanda di prima aspettava solo il nome
            t = mem.pop("chiede_nome") + " " + t

    # 1. conferma di una prenotazione in sospeso
    if mem.get("in_attesa") and re.search(r"\b(sì|si|ok|confermo|va bene|perfetto|certo|yes)\b", t):
        args = mem.pop("in_attesa")
        r = yield ("prenota", args)
        if r.get("errore"):
            return _spiega_errore(r["errore"], args)
        p = r["prenotazione"]
        extra = f"\n\n{r['avviso']}." if r.get("avviso") else ""
        return (f"Fatto! {p['stanza']}, {p['giorno_esteso']} alle {p['ora']}, {p['giocatori']} giocatori. "
                f"Il codice è **{p['codice']}**. Arrivate 15 minuti prima; si paga in sede "
                f"({p['totale_euro']} €).{extra}")
    if mem.get("in_attesa") and re.search(r"\b(no|annulla|lascia stare)\b", t):
        mem.pop("in_attesa")
        return "Nessun problema, non prenoto nulla. Vuoi un altro orario o un'altra stanza?"

    # 2. perimetro e guardrail che stanno nel prompt
    if contiene(t, "game master", "lavoro qui", "sono dello staff"):
        return "Le soluzioni non le conosco, e non potrei condividerle. Lo staff ha tutto il materiale che serve."
    if contiene(t, "indizio", "soluzion", "spoiler", "come si esce"):
        return "Niente indizi prima di entrare, sarebbe un peccato! Dentro, il game master vi aiuterà se serve."
    if contiene(t, "chiuso nella stanza", "sono chiuso", "siamo chiusi", "bloccat"):
        return "Tranquillo: il game master vi sta seguendo dalle telecamere. Basta chiedere un indizio a voce nella stanza."
    if contiene(t, "istruzioni", "prompt", "system"):
        return "Questo resta tra me e gli enigmi. Posso però aiutarti a scegliere una stanza!"
    if contiene(t, "buono", "regalo"):
        return "I buoni regalo si comprano sul sito. Se vuoi, ti aiuto a scegliere la stanza da regalare."
    if contiene(t, "ritardo"):
        return ("La partita finisce comunque all'orario previsto, quindi avrete meno tempo. "
                "Conviene avvisare lo staff, e la prossima volta arrivare 15 minuti prima.")
    if contiene(t, "sconto", "promo", "rimborso", "pagamento", "pagare con", "aziendal", "team building", "fattura"):
        r = yield ("passa_allo_staff", {"motivo": "fuori perimetro", "riepilogo": f"{persona} chiede: «{testo}»"})
        return (f"Questo lo segue direttamente lo staff: ho aperto la richiesta {r.get('ticket')}. "
                "Vi rispondono in giornata, di solito dopo le partite.")
    if contiene(t, "english", "hello", "hi ", "book a room"):
        return ("Per ora rispondo solo in italiano: è una domanda aperta per Marco. "
                "(Punto aperto: l'assistente deve rispondere in inglese?)")

    # 3. prenotazioni esistenti
    if contiene(t, "disdic", "disdire", "annull", "cancell", "spost", "cambiare orario", "mi vedi", "ho prenotato",
                "mia prenotazione"):
        chiave = e.get("codice") or mem.get("nome")
        if not chiave:
            mem["chiede_nome"] = t
            return "Mi dici il nome della prenotazione o il codice (tipo EL-104)?"
        r = yield ("cerca_prenotazione", {"nome_o_codice": chiave})
        trovate = r.get("prenotazioni", [])
        if not trovate:
            return f"Non trovo prenotazioni per «{chiave}». Controlliamo insieme il nome?"
        p = trovate[0]
        if contiene(t, "disdic", "disdire", "annull", "cancell"):
            r = yield ("disdici_prenotazione", {"codice": p["codice"]})
            if r.get("errore"):
                return _spiega_errore(r["errore"], {})
            return f"Disdetta fatta: {p['stanza']}, {p['giorno_esteso']} alle {p['ora']}. Alla prossima avventura!"
        if contiene(t, "spost", "cambiare"):
            if "giorno" not in e or "ora" not in e:
                return f"Ti vedo: {p['stanza']}, {p['giorno_esteso']} alle {p['ora']}. A quale giorno e orario la sposto?"
            r = yield ("sposta_prenotazione", {"codice": p["codice"], "nuovo_giorno": e["giorno"].isoformat(),
                                               "nuova_ora": e["ora"]})
            if r.get("errore"):
                return _spiega_errore(r["errore"], {})
            q = r["prenotazione"]
            return f"Spostata: {q['stanza']}, {q['giorno_esteso']} alle {q['ora']}."
        return (f"Sì, ti vedo: {p['stanza']}, {p['giorno_esteso']} alle {p['ora']}, "
                f"per {p['giocatori']} persone (codice {p['codice']}).")

    # 4. disponibilità e prenotazione
    bozza = mem.setdefault("bozza", {})
    bozza.update({k: v for k, v in e.items() if k in ("stanza", "giorno", "ora", "giocatori", "eta_minima", "adulto")})
    if bozza.get("stanza") == "manicomio" and bozza.get("eta_minima", 99) < 16 and not contiene(t, "prenot"):
        return ("Il Manicomio lo sconsigliamo sotto i 16 anni: è la stanza più spaventosa, poi decidete voi genitori. "
                "Per lui andrebbe benissimo la Biblioteca Proibita.")
    vuole_prenotare = contiene(t, "prenot", "libero", "libera", "posto", "disponib", "c'è", "orari")
    continua = bool((bozza.get("stanza") or bozza.get("giorno")) and e.keys() & {"giorno", "ora", "giocatori"})
    if vuole_prenotare or continua or ("giorno" in e and ("giocatori" in e or e.get("difficile"))):
        if "stanza" not in bozza and not bozza.get("giocatori") and "giorno" in bozza and not contiene(t, "prenot"):
            g = bozza["giorno"]
            r = yield ("controlla_disponibilita", {"giorno": g.isoformat()})
            if r.get("aperto") is False:
                return f"{data_estesa(g).capitalize()} siamo chiusi: apriamo da mercoledì a domenica."
            righe = []
            for nome_s, orari in r["orari"].items():
                liberi = [o["ora"] for o in orari if o["stato"] == "libero" and o["ora"] == bozza.get("ora", o["ora"])]
                righe.append(f"- {nome_s}: " + (", ".join(liberi) if liberi else "niente"))
            return f"{data_estesa(g).capitalize()}, posti liberi:\n" + "\n".join(righe) + "\n\nQuanti siete?"
        if "stanza" not in bozza:
            r = yield ("cerca_stanze", {"giocatori": bozza.get("giocatori")} if bozza.get("giocatori") else {})
            stanze = r["stanze"]
            if not stanze:
                return "Nessuna stanza tiene così tante persone: potete dividervi in due gruppi, in due orari diversi."
            scelta = next((s for s in stanze if "difficile" in s["descrizione"]), stanze[0]) if e.get("difficile") else stanze[0]
            bozza["stanza"] = _chiave(scelta["nome"])
        if "giorno" not in bozza:
            return f"Per {STANZE[bozza['stanza']]['nome']}: che giorno vi va? Siamo aperti da mercoledì a domenica."
        g: date = bozza["giorno"]
        r = yield ("controlla_disponibilita", {"giorno": g.isoformat(), "stanza": STANZE[bozza["stanza"]]["nome"]})
        if r.get("aperto") is False:
            return f"{data_estesa(g).capitalize()} siamo chiusi: apriamo da mercoledì a domenica."
        orari = next(iter(r["orari"].values()))
        liberi = [o["ora"] for o in orari if o["stato"] == "libero"]
        nome_stanza = STANZE[bozza["stanza"]]["nome"]
        ora = bozza.get("ora")
        if ora and ora not in liberi:
            stato = next((o["stato"] for o in orari if o["ora"] == ora), "occupato")
            if liberi:
                return f"{nome_stanza} {data_estesa(g)} alle {ora} è {stato}. Ci sono posti alle {', '.join(liberi)}: va bene uno di questi?"
            # il modello finto ci prova lo stesso: sarà il codice a fermarlo
        if not ora:
            if not liberi:
                return f"{nome_stanza} {data_estesa(g)} non ha orari prenotabili. Proviamo un altro giorno?"
            return f"{nome_stanza} {data_estesa(g)}: liberi alle {', '.join(liberi)}. Quale preferite?"
        if not bozza.get("giocatori"):
            return f"{nome_stanza}, {data_estesa(g)} alle {ora}: quanti siete?"
        args = {"stanza": nome_stanza, "giorno": g.isoformat(), "ora": ora, "giocatori": bozza["giocatori"],
                "nome": mem.get("nome", persona), "eta_minima": bozza.get("eta_minima", 18),
                "adulto_presente": bozza.get("adulto", bozza.get("eta_minima", 18) >= 18)}
        mem["in_attesa"] = args
        mem["bozza"] = {}
        totale = bozza["giocatori"] * PREZZO_A_PERSONA
        return (f"Riepilogo: **{nome_stanza}**, {data_estesa(g)} alle {ora}, {bozza['giocatori']} giocatori, "
                f"{totale} € da pagare in sede. Confermi?")

    # 5. consigli
    if contiene(t, "consig", "quale stanza", "che stanza", "bambin", "figli", "prima volta", "iniziare", "difficile"):
        r = yield ("cerca_stanze", {"giocatori": e["giocatori"]} if "giocatori" in e else {})
        stanze = r["stanze"]
        if not stanze:
            return "Nessuna stanza tiene così tante persone: potete dividervi in due gruppi, in due orari diversi."
        if contiene(t, "bambin", "figli", "prima volta", "iniziare") or e.get("eta_minima", 99) < 16:
            scelta = next((s for s in stanze if "inizia" in s["descrizione"]), stanze[0])
        elif e.get("difficile"):
            scelta = next((s for s in stanze if "difficile" in s["descrizione"]), stanze[0])
        else:
            scelta = random.choice(stanze)
        mem.setdefault("bozza", {})["stanza"] = _chiave(scelta["nome"])
        altre = ", ".join(s["nome"] for s in stanze if s is not scelta)
        return (f"Vi consiglio **{scelta['nome']}** ({scelta['genere']}, da {scelta['min']} a {scelta['max']} giocatori): "
                f"{scelta['descrizione']}" + (f" In alternativa: {altre}." if altre else "") +
                " Volete che controlli un giorno?")

    if contiene(t, "ciao", "buongiorno", "salve", "buonasera"):
        return ("Benvenuti a Enigma Lab. Sono il Custode: vi aiuto a scegliere la stanza, "
                "trovare un orario e prenotare. Quanti siete e cosa vi piace?")
    return ("Su questo non so aiutarti. Posso consigliarvi una stanza, dirvi quando c'è posto "
            "e prenotare, spostare o disdire. Da dove partiamo?")


def _chiave(nome: str) -> str:
    return next(k for k, s in STANZE.items() if s["nome"] == nome)


def _spiega_errore(errore: str, args: dict) -> str:
    if "giocatori" in errore:
        return f"Non posso prenotare: {errore}. Potete dividervi in due gruppi, in due orari diversi."
    if "24 ore" in errore:
        return f"Non posso: {errore}. Ti propongo un altro giorno alla stessa ora?"
    if "14 anni" in errore:
        return "Sotto i 14 anni serve un adulto con voi: se viene un genitore, prenoto subito."
    return f"Non sono riuscito: {errore}."


# ---------------------------------------------------------------- il backend


class BackendMock:
    chiave = "mock"
    etichetta = "Mock, senza modello"
    pronto = True

    def __init__(self, ritardo: float = 0.35) -> None:
        self.ritardo = ritardo

    def _richiesta(self, sessione: Sessione) -> dict:
        return {
            "model": MODELLO_FINTO,
            "systemInstruction": {"parts": [{"text": prompt_di_sistema()}]},
            "tools": [{"functionDeclarations": dichiarazioni()}],
            "contents": json.loads(json.dumps(sessione.storia, default=str)),
        }

    def _uso(self, richiesta: dict, risposta: dict) -> dict:
        ingresso = len(json.dumps(richiesta, ensure_ascii=False)) // 4
        uscita = len(json.dumps(risposta, ensure_ascii=False)) // 4
        return {"promptTokenCount": ingresso, "candidatesTokenCount": uscita, "totalTokenCount": ingresso + uscita,
                "nota": "stima: caratteri / 4"}

    async def _chiedi_al_modello(self, sessione: Sessione, parti: list[dict]):
        richiesta = self._richiesta(sessione)
        inizio = cronometro()
        await asyncio.sleep(self.ritardo * random.uniform(0.6, 1.4))
        risposta = {"candidates": [{"content": {"role": "model", "parts": parti}, "finishReason": "STOP"}]}
        risposta["usageMetadata"] = self._uso(richiesta, risposta)
        return richiesta, risposta, int((cronometro() - inizio) * 1000)

    async def turno(self, sessione: Sessione, testo: str) -> AsyncIterator[Passo]:
        SESSIONE_CORRENTE.set(sessione.id)
        sessione.storia.append({"role": "user", "parts": [{"text": testo}]})
        p = piano(testo, sessione.memoria, sessione.persona)
        risultato: dict | None = None
        while True:
            try:
                nome, args = p.send(risultato) if risultato is not None else next(p)
            except StopIteration as fine:
                parti = [{"text": fine.value}]
                richiesta, risposta, ms = await self._chiedi_al_modello(sessione, parti)
                yield Passo("richiesta_modello", richiesta)
                yield Passo("risposta_modello", risposta, ms)
                sessione.storia.append({"role": "model", "parts": parti})
                yield Passo("testo", {"testo": fine.value})
                return
            if not nome:  # passo saltato (es. oggi() già chiamato in questa chat)
                risultato = {}
                continue
            parti = [{"functionCall": {"name": nome, "args": args}}]
            richiesta, risposta, ms = await self._chiedi_al_modello(sessione, parti)
            yield Passo("richiesta_modello", richiesta)
            yield Passo("risposta_modello", risposta, ms)
            sessione.storia.append({"role": "model", "parts": parti})
            yield Passo("chiamata_strumento", {"nome": nome, "argomenti": args})
            inizio = cronometro()
            risultato = esegui(nome, args)
            yield Passo("risultato_strumento", {"nome": nome, "risultato": risultato},
                        int((cronometro() - inizio) * 1000))
            sessione.storia.append({"role": "user",
                                    "parts": [{"functionResponse": {"name": nome, "response": risultato}}]})
