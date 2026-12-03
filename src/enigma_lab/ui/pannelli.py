"""Le schede di destra (oltre al calendario): comportamento, strumenti, debug."""

from __future__ import annotations

import inspect
import json
from functools import partial
from html import escape

from nicegui import ui

from ..istruzioni import SEZIONI, prompt_di_sistema
from ..stato import STATO, Evento
from ..strumenti import CATALOGO, dichiarazione, firma_leggibile
from . import tema

COLORI_SEZIONE = {
    "identita": "var(--night)",
    "visione": "var(--violet)",
    "capacita": "var(--orange)",
    "limiti": "var(--ok)",
    "perimetro": "var(--night)",
    "conosce": "var(--night)",
    "utilizza": "var(--night)",
}
ORIGINI = {
    "form": ("dal form", "b-form", "Uno dei quattro strumenti dichiarati agli studenti nella Fase 2 del form."),
    "slide": ("dalle slide", "b-slide", "Compare nelle slide della lezione."),
    "proposta": ("proposta", "b-proposta", "In più rispetto al form: da decidere insieme."),
}


# ---------------------------------------------------------------- comportamento


class VistaComportamento:
    """Le sette sezioni dell'identikit: tre dagli studenti, quattro nostre. In fila diventano il prompt.

    In proiezione si leggono come testo (markdown), grande; la matita apre la casella per modificarle.
    Le tre degli studenti sono in vista, le nostre quattro stanno chiuse sotto.
    """

    def __init__(self) -> None:
        self.in_modifica: set[str] = set()
        with ui.column().classes("w-full gap-4"):
            with ui.row().classes("w-full items-center gap-3 no-wrap"):
                ui.html("<div style='font-size:1.1rem;color:var(--ink-2)'>Tre sezioni vengono <b>dalle vostre "
                        "risposte</b>, condensate da un assistente AI; quattro le abbiamo scritte noi. In fila, diventano il "
                        "prompt di sistema.</div>", sanitize=False)
                ui.space()
                with ui.button(icon="more_vert").props("flat round").tooltip("File delle istruzioni"):
                    with ui.menu():
                        ui.menu_item("Ricarica da file", on_click=self.ricarica)
                        ui.menu_item("Salva su file…", on_click=lambda: tema.conferma(
                            "Salvare le istruzioni sui file?", "Le modifiche fatte qui sovrascrivono i file .md del "
                            "comportamento. Senza salvare valgono lo stesso, fino al riavvio.", "Salva", self.salva))
            self.studenti = ui.column().classes("w-full gap-4")
            with ui.expansion("Le quattro sezioni scritte da noi", icon="edit_note").classes("w-full card-d").props(
                    "header-class=text-lg"):
                self.nostre = ui.column().classes("w-full gap-4 p-2")
            with ui.expansion("Il prompt di sistema che arriva al modello", icon="description").classes(
                    "w-full card-d").props("header-class=text-lg"):
                self.prompt = ui.code(prompt_di_sistema(), language="markdown").classes("w-full")
            self._disegna()

    def _disegna(self) -> None:
        self.studenti.clear()
        self.nostre.clear()
        for s in SEZIONI:
            studenti = "studenti" in s.fonte
            with (self.studenti if studenti else self.nostre):
                self._scheda(s, studenti)

    def _scheda(self, s, studenti: bool) -> None:
        with ui.column().classes("card-d p-5 gap-2 w-full").style(f"border-top:5px solid {COLORI_SEZIONE[s.chiave]}"):
            with ui.row().classes("w-full items-center gap-3 no-wrap"):
                ui.label(s.titolo).classes("text-xl font-medium")
                ui.html(f"<span class='badge {'b-form' if studenti else 'b-slide'}'>{escape(s.fonte)}</span>",
                        sanitize=False).tooltip(s.file)
                ui.space()
                modifica = s.chiave in self.in_modifica
                ui.button(icon="check" if modifica else "edit", on_click=partial(self._commuta, s.chiave)).props(
                    "flat round dense").tooltip("Fatto" if modifica else "Modifica il testo")
            if s.chiave in self.in_modifica:
                ui.textarea(value=s.testo, on_change=lambda e, s=s: self._cambia(s, e.value)).props(
                    "outlined autogrow").classes("w-full")
            else:
                ui.markdown(s.testo).classes("sez w-full")

    def _commuta(self, chiave: str) -> None:
        self.in_modifica ^= {chiave}
        self._disegna()

    def _cambia(self, sezione, valore: str) -> None:
        sezione.testo = valore
        self.prompt.content = prompt_di_sistema()

    def salva(self) -> None:
        for s in SEZIONI:
            s.salva()
        ui.notify("Istruzioni salvate nei file .md", type="positive")

    def ricarica(self) -> None:
        for s in SEZIONI:
            s.carica()
        self._disegna()
        self.prompt.content = prompt_di_sistema()
        ui.notify("Istruzioni ricaricate dai file .md")


# ---------------------------------------------------------------- strumenti


def vista_strumenti() -> None:
    conteggi = {k: sum(1 for s in CATALOGO if s["origine"] == k) for k in ORIGINI}
    with ui.column().classes("w-full gap-4"):
        ui.html(
            "<div class='label'>Gli strumenti (function calling)</div>"
            "<div style='font-size:.85rem;color:var(--ink-2);max-width:78ch'>Funzioni Python con type hint e "
            "docstring: ADK le passa a Gemini così come sono. Le regole che non possono cedere stanno qui dentro, "
            "non nel prompt. "
            f"<span class='badge b-form'>{conteggi['form']} dal form</span> "
            f"<span class='badge b-slide'>{conteggi['slide']} dalle slide</span> "
            f"<span class='badge b-proposta'>{conteggi['proposta']} proposte</span></div>", sanitize=False)
        with ui.grid(columns=2).classes("w-full gap-4"):
            for voce in CATALOGO:
                f = voce["funzione"]
                nome_o, classe_o, spiega_o = ORIGINI[voce["origine"]]
                with ui.column().classes("card-d p-4 gap-2"):
                    with ui.row().classes("w-full items-start gap-2 no-wrap"):
                        ui.label(firma_leggibile(f)).classes("mono grow").style("color:var(--violet-ink);word-break:break-word")
                        ui.html(f"<span class='badge {classe_o}'>{nome_o}</span>", sanitize=False).tooltip(spiega_o)
                    ui.label(inspect.getdoc(f) or "").classes("text-sm").style("color:var(--ink-2)")
                    if voce["regole"]:
                        with ui.column().classes("gap-1"):
                            ui.label("Regole nel codice").classes("label")
                            for r in voce["regole"]:
                                ui.html(f"<span style='font-size:.8rem'>🔒 {escape(r)}</span>", sanitize=False)
                    with ui.expansion("Dichiarazione per Gemini").props("dense").classes("w-full text-xs"):
                        ui.code(json.dumps(dichiarazione(f), indent=2, ensure_ascii=False), language="json").classes("w-full")
        with ui.row().classes("w-full gap-4"):
            with ui.column().classes("card-d p-4 gap-1 grow").style("border-top:4px solid var(--err)"):
                ui.label("Non ci sono, apposta").classes("label")
                ui.label("Le soluzioni delle stanze: l'agente non le può rivelare perché non le ha. "
                         "Pagamenti e rimborsi: niente strumento, si passa allo staff.").classes("text-sm")
            with ui.column().classes("card-d p-4 gap-1 grow").style("border-top:4px solid var(--orange)"):
                ui.label("Da discutere").classes("label")
                ui.label("cerca_prenotazione serve per «mi vedi?» (prenotazioni al telefono). passa_allo_staff "
                         "rende esplicito il passaggio di mano. Il form ne dichiara quattro: le aggiungiamo o le "
                         "teniamo nel prompt?").classes("text-sm")


# ---------------------------------------------------------------- debug


ETICHETTE_TIPO = {
    "richiesta_modello": "→ modello",
    "risposta_modello": "← modello",
    "chiamata_strumento": "→ tool",
    "risultato_strumento": "← tool",
    "testo": "finale",
    "errore": "errore",
}


class VistaDebug:
    """Tutto quello che va e torna dal modello, per tutte le chat: per vedere cosa fa davvero l'agente."""

    def __init__(self) -> None:
        self.filtro = "tutte"
        self.solo_tool = False
        self.selezionato: int | None = None
        self._firma: tuple = ()
        with ui.column().classes("w-full gap-3"):
            self.statistiche = ui.row().classes("w-full gap-3 no-wrap")
            with ui.row().classes("w-full items-center gap-3"):
                self.scelta = ui.select({"tutte": "Tutte le chat"}, value="tutte", on_change=self._filtra).props(
                    "dense outlined").style("min-width:200px")
                ui.switch("solo strumenti", on_change=self._solo_tool).props("dense")
                ui.space()
                ui.button("Esporta JSON", icon="download", on_click=self.esporta).props("flat no-caps dense")
            with ui.row().classes("w-full gap-4 no-wrap items-stretch").style("height:calc(100vh - 330px);min-height:320px"):
                with ui.scroll_area().classes("card-d h-full").style("flex:0 0 58%;height:100%") as self.scorri:
                    self.lista = ui.column().classes("w-full gap-0 p-1")
                with ui.column().classes("card-d grow p-3 gap-2 h-full").style("min-width:0;overflow:auto;flex-wrap:nowrap"):
                    self.dettaglio = ui.column().classes("w-full gap-2")
        self.aggiorna()

    def _filtra(self, e) -> None:
        self.filtro = e.value
        self.aggiorna(forza=True)

    def _solo_tool(self, e) -> None:
        self.solo_tool = e.value
        self.aggiorna(forza=True)

    def _eventi(self) -> list[Evento]:
        ev = STATO.traccia
        if self.filtro != "tutte":
            ev = [e for e in ev if e.sessione == self.filtro]
        if self.solo_tool:
            ev = [e for e in ev if e.tipo in ("chiamata_strumento", "risultato_strumento")]
        return ev[-200:]

    def seleziona(self, eid: int) -> None:
        self.selezionato = eid
        self.aggiorna(forza=True)

    def esporta(self) -> None:
        dati = [{"id": e.id, "ora": e.ora.isoformat(), "chat": e.sessione, "persona": e.persona, "turno": e.turno,
                 "tipo": e.tipo, "titolo": e.titolo, "durata_ms": e.durata_ms, "dati": e.dati} for e in STATO.traccia]
        ui.download.content(json.dumps(dati, indent=2, ensure_ascii=False, default=str), "enigma-lab-traccia.json")

    def aggiorna(self, forza: bool = False) -> None:
        firma = (len(STATO.traccia), len(STATO.sessioni), self.filtro, self.solo_tool, self.selezionato)
        if not forza and firma == self._firma:
            return
        self._firma = firma
        opzioni = {"tutte": "Tutte le chat"} | {s.id: s.persona for s in STATO.sessioni.values()}
        if self.scelta.options != opzioni:
            self.scelta.set_options(opzioni, value=self.filtro if self.filtro in opzioni else "tutte")
        self._statistiche()
        eventi = self._eventi()
        colori = {s.id: s.colore for s in STATO.sessioni.values()}
        self.lista.clear()
        with self.lista:
            if not eventi:
                ui.label("Ancora niente: scrivi in una chat.").classes("text-sm p-3").style("color:var(--ink-3)")
            for e in reversed(eventi):  # i più recenti in alto
                classe = "ev sel" if e.id == self.selezionato else "ev"
                ms = f"{e.durata_ms} ms" if e.durata_ms is not None else ""
                colore = colori.get(e.sessione, "var(--line)")
                ui.html(
                    f"<span style='display:flex;gap:5px;align-items:center;overflow:hidden'><span class='dot' style='--c:{colore}'></span>"
                    f"<span style='white-space:nowrap;overflow:hidden;text-overflow:ellipsis'>{escape(e.persona)}</span></span>"
                    f"<span class='tipo-{e.tipo}' style='white-space:nowrap;overflow:hidden;text-overflow:ellipsis'>{escape(e.titolo)}</span>"
                    f"<span class='ms'>{ms}</span>", sanitize=False
                ).classes(classe + " w-full").on("click", partial(self.seleziona, e.id))
        self._dettaglio()

    def _statistiche(self) -> None:
        t = STATO.traccia
        modello = sum(e.tipo == "risposta_modello" for e in t)
        tool = sum(e.tipo == "chiamata_strumento" for e in t)
        rifiuti = sum(e.tipo == "risultato_strumento" and isinstance(e.dati.get("risultato"), dict)
                      and "errore" in e.dati["risultato"] for e in t)
        token = sum(e.dati.get("usageMetadata", {}).get("totalTokenCount", 0) for e in t if e.tipo == "risposta_modello")
        self.statistiche.clear()
        with self.statistiche:
            for n, etichetta, colore in [(modello, "chiamate al modello", "var(--violet)"),
                                         (tool, "chiamate agli strumenti", "var(--orange)"),
                                         (rifiuti, "rifiutate dal codice", "var(--err)"),
                                         (f"{token:,}".replace(",", "."), "token", "var(--ink)")]:
                ui.html(f"<div class='n' style='color:{colore}'>{n}</div><div class='label'>{etichetta}</div>",
                        sanitize=False).classes("card-d stat")

    def _dettaglio(self) -> None:
        self.dettaglio.clear()
        e = next((x for x in STATO.traccia if x.id == self.selezionato), None)
        with self.dettaglio:
            if e is None:
                ui.label("Clicca un evento per vedere il JSON che va o torna da Gemini.").classes("text-sm").style(
                    "color:var(--ink-3)")
                return
            ui.html(f"<div class='label'>{ETICHETTE_TIPO.get(e.tipo, e.tipo)} · {escape(e.persona)} · turno {e.turno}"
                    f"</div><div class='text-base font-medium'>{escape(e.titolo)}</div>", sanitize=False)
            dati = e.dati
            if e.tipo == "richiesta_modello":
                ui.label(f"{len(dati.get('contents', []))} messaggi in contesto (contents), "
                         f"{len(dati.get('tools', [{}])[0].get('functionDeclarations', []))} strumenti dichiarati, "
                         "prompt di sistema in systemInstruction.").classes("text-xs").style("color:var(--ink-2)")
            ui.code(json.dumps(dati, indent=2, ensure_ascii=False, default=str), language="json").classes("w-full text-xs")
