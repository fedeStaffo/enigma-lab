"""La pagina: chat a sinistra, calendario / comportamento / strumenti / debug a destra."""

from __future__ import annotations

import os

from nicegui import ui

from .. import runtime
from html import escape

from ..backend import DISPONIBILI
from ..istruzioni import nome_agente
from ..dominio import GESTIONALE, adesso, data_estesa
from ..stato import STATO
from . import cofano as _cofano  # noqa: F401  (registra la pagina /cofano)
from . import tema
from .calendario import VistaCalendario
from .chat import VistaChat
from .pannelli import VistaComportamento, VistaDebug, vista_strumenti


def testata() -> None:
    with ui.row().classes("testata no-wrap"):
        ui.html("<h1>Enigma Lab</h1>", sanitize=False)
        ui.html(f"<span class='pill pill-nome'>🗝 {escape(nome_agente())}</span>", sanitize=False).tooltip(
            "Il nome dell'agente: scelto tra quelli proposti nel form")
        ora = adesso()
        ui.html(f"<span class='pill pill-night'>🕰 {data_estesa(ora)}, {ora:%H:%M}</span>", sanitize=False).tooltip(
            "L'orologio della demo: il giorno della lezione. Si cambia con ENIGMA_OGGI.")
        ui.space()
        opzioni = {b.chiave: b.etichetta + ("" if b.pronto else " (da collegare)") for b in DISPONIBILI}
        dettagli = {b.chiave: b for b in DISPONIBILI}

        def cambia(e) -> None:
            info = dettagli[e.value]
            if not info.pronto:
                ui.notify(f"{info.etichetta}: {info.dettaglio} Non ancora collegato.", type="warning")
                e.sender.value = runtime.BACKEND["attivo"].chiave
                return
            runtime.usa_backend(e.value)
            ui.notify(f"Backend: {info.etichetta}")

        def azzera() -> None:
            STATO.azzera()
            ui.notify("Demo azzerata: calendario di esempio, nessuna chat.")

        ui.button("Sotto il cofano", icon="engineering", on_click=lambda: ui.navigate.to("/cofano")).props(
            "outline no-caps color=white").tooltip("Cosa è diventato il testo degli studenti: prompt, codice, architettura")
        ui.button("Azzera", icon="restart_alt", on_click=lambda: tema.conferma(
            "Azzerare la demo?", "Si chiudono tutte le chat, si svuota la traccia e il calendario torna quello "
            "d'esempio. Il comportamento dell'agente non cambia.", "Azzera", azzera)).props(
            "flat no-caps color=white").tooltip("Ricomincia da capo: chat e calendario")
        # Il backend non si tocca in aula: sta in un menu, non in vista.
        with ui.button(icon="more_vert").props("flat round color=white").tooltip("Impostazioni"):
            with ui.menu(), ui.column().classes("p-3 gap-1"):
                ui.label("Chi risponde nelle chat").classes("label")
                ui.select(opzioni, value=runtime.BACKEND["attivo"].chiave, on_change=cambia).props(
                    "dense outlined options-dense").style("min-width:240px")


@ui.page("/")
def pagina() -> None:
    tema.applica()
    ui.page_title("Enigma Lab · banco di prova")
    testata()
    with ui.row().classes("w-full no-wrap gap-5 px-5 pt-4 pb-4").style("height:calc(100vh - 4.6rem)"):
        with ui.column().classes("h-full gap-0").style("width:42%;min-width:380px;flex-shrink:0"):
            chat = VistaChat()
        with ui.column().classes("h-full grow gap-0").style("min-width:0"):
            with ui.tabs().classes("pannelli-tabs").props("align=left dense inline-label no-caps active-color=primary indicator-color=primary") as schede:
                t_cal = ui.tab("calendario", "Calendario", icon="calendar_month")
                t_com = ui.tab("comportamento", "Comportamento", icon="psychology")
                t_str = ui.tab("strumenti", "Strumenti", icon="build")
                t_dbg = ui.tab("debug", "Debug", icon="bug_report")
            with ui.tab_panels(schede, value=t_cal, animated=False).classes("pannelli w-full grow").style(
                    "background:transparent;overflow:auto"):
                with ui.tab_panel(t_cal):
                    calendario = VistaCalendario()
                with ui.tab_panel(t_com):
                    VistaComportamento()
                with ui.tab_panel(t_str):
                    vista_strumenti()
                with ui.tab_panel(t_dbg):
                    debug = VistaDebug()

    visto = {"stato": -1, "gestionale": -1}

    def guarda() -> None:
        if visto["stato"] != STATO.versione:
            visto["stato"] = STATO.versione
            chat.aggiorna()
            debug.aggiorna()
        if visto["gestionale"] != GESTIONALE.versione:
            visto["gestionale"] = GESTIONALE.versione
            calendario.aggiorna()

    ui.timer(0.25, guarda)


def avvia() -> None:
    ui.run(
        title="Enigma Lab · banco di prova",
        host=os.environ.get("ENIGMA_HOST", "127.0.0.1"),
        port=int(os.environ.get("ENIGMA_PORT", "8080")),
        favicon="🗝️",
        reload=os.environ.get("ENIGMA_RELOAD", "0") == "1",
        show=os.environ.get("ENIGMA_APRI", "1") == "1",
        language="it",
    )
