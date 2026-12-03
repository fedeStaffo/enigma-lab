"""Il calendario delle stanze: si riempie mentre si chatta."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from html import escape

from nicegui import ui

from ..dominio import GESTIONALE, NOMI_GIORNI, NOMI_MESI, ORARI, ORE_ANTICIPO, STANZE, adesso, inizio_partita
from ..stato import STATO
from ..strumenti import TICKET_STAFF

ICONE_CANALE = {"telefono": "☎", "sito": "🌐", "chat": "💬"}


def _lunedi(giorno: date) -> date:
    return giorno - timedelta(days=giorno.weekday())


def _cella(stanza: str, giorno: date, ora: str) -> str:
    s = STANZE[stanza]
    corto = s["nome"].replace("Il ", "").replace("La ", "").replace("Colpo alla ", "").split()[0]
    p = GESTIONALE.occupato(stanza, giorno, ora)
    if p:
        colore_chat = ""
        if p.sessione and p.sessione in STATO.sessioni:
            sessione = STATO.sessioni[p.sessione]
            colore_chat = f" <span class='dot' style='--c:{sessione.colore}'></span>"
        nuovo = " nuovo" if (datetime.now() - p.creata).total_seconds() < 6 else ""
        titolo = escape(f"{s['nome']} · {p.codice} · {p.nome} · {p.giocatori} giocatori · da {p.canale}")
        return (f"<div class='slot preso{nuovo}' style='--c:{s['colore']}' title='{titolo}'>"
                f"<span class='s-n'>{escape(corto)}{colore_chat}</span>"
                f"<span class='s-d'>{ICONE_CANALE.get(p.canale, '')} {p.giocatori} · {escape(p.nome)}</span></div>")
    if inizio_partita(giorno, ora) < adesso():
        return (f"<div class='slot bloccato' style='opacity:.55'>"
                f"<span class='s-n'>{escape(corto)}</span><span class='s-d'>passato</span></div>")
    if inizio_partita(giorno, ora) - adesso() < timedelta(hours=ORE_ANTICIPO):
        return (f"<div class='slot bloccato' title='Entro 24 ore: non prenotabile'>"
                f"<span class='s-n'>{escape(corto)}</span><span class='s-d'>entro 24 h</span></div>")
    return f"<div class='slot libero'><span class='s-n'>{escape(corto)}</span><span class='s-d'>libero</span></div>"


def griglia_html(lunedi: date) -> str:
    giorni = [lunedi + timedelta(days=i) for i in range(2, 7)]  # da mercoledì a domenica
    oggi = adesso().date()
    # In proiezione i giorni passati sono solo rumore: da oggi in poi, così le celle sono larghe.
    giorni = [g for g in giorni if g >= oggi] or giorni
    parti = [f"<div class='cal' style='--giorni:{len(giorni)}'><div></div>"]
    for g in giorni:
        classe = "cal-h oggi" if g == oggi else "cal-h"
        parti.append(f"<div class='{classe}'>{NOMI_GIORNI[g.weekday()]} {g.day} {NOMI_MESI[g.month - 1][:3]}</div>")
    for ora in ORARI:
        parti.append(f"<div class='cal-ora'>{ora}</div>")
        for g in giorni:
            celle = "".join(_cella(k, g, ora) for k in STANZE)
            parti.append(f"<div class='cal-cella'>{celle}</div>")
    parti.append("</div>")
    return "".join(parti)


def legenda_html() -> str:
    stanze = "".join(
        f"<span style='display:inline-flex;align-items:center;gap:6px;margin-right:14px'>"
        f"<span class='dot' style='--c:{s['colore']}'></span>{escape(s['nome'])} "
        f"<span style='color:var(--ink-3)'>{s['min']}–{s['max']}</span></span>"
        for s in STANZE.values()
    )
    return (f"<div style='font-size:.95rem;color:var(--ink-2);display:flex;flex-wrap:wrap;gap:6px 0'>{stanze}"
            "<span style='margin-left:auto'>☎ telefono · 🌐 sito · 💬 chat (pallino = colore della chat)</span></div>")


class VistaCalendario:
    def __init__(self) -> None:
        self.lunedi = _lunedi(adesso().date())
        with ui.column().classes("w-full gap-3"):
            with ui.row().classes("w-full items-center gap-2"):
                ui.button(icon="chevron_left", on_click=lambda: self.sposta(-7)).props("flat round dense")
                self.titolo = ui.label().classes("text-lg font-medium")
                ui.button(icon="chevron_right", on_click=lambda: self.sposta(7)).props("flat round dense")
                ui.button("Questa settimana", on_click=self.torna).props("flat dense no-caps")
                ui.space()
                self.conteggio = ui.html("", sanitize=False)
            self.griglia = ui.html("", sanitize=False).classes("w-full")
            ui.html(legenda_html(), sanitize=False).classes("w-full")
            with ui.column().classes("w-full gap-1 mt-2") as self.box_ticket:
                ui.html("<span class='label'>Passati allo staff</span>", sanitize=False)
                self.ticket = ui.column().classes("w-full gap-1")
        self.aggiorna()

    def sposta(self, giorni: int) -> None:
        self.lunedi += timedelta(days=giorni)
        self.aggiorna()

    def torna(self) -> None:
        self.lunedi = _lunedi(adesso().date())
        self.aggiorna()

    def aggiorna(self) -> None:
        fine = self.lunedi + timedelta(days=6)
        self.titolo.set_text(f"Settimana {self.lunedi.day} – {fine.day} {NOMI_MESI[fine.month - 1]} {fine.year}")
        self.griglia.set_content(griglia_html(self.lunedi))
        da_chat = sum(1 for p in GESTIONALE.prenotazioni.values() if p.canale == "chat")
        self.conteggio.set_content(
            f"<span class='badge b-form'>{len(GESTIONALE.prenotazioni)} prenotazioni</span> "
            f"<span class='badge b-proposta'>{da_chat} dalla chat</span>")
        self.box_ticket.set_visibility(bool(TICKET_STAFF))  # vuoto non si mostra
        self.ticket.clear()
        with self.ticket:
            for t in TICKET_STAFF[-5:]:
                ui.label(f"{t['numero']} · {t['riepilogo']}")
