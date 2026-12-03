"""La pagina /cofano: le parole degli studenti, diventate prompt, codice, architettura, o lasciate a un umano.

Tutto quello che si vede viene da istruzioni/cofano.json (vedi enigma_lab/cofano.py): quando il comando
«genera comportamento» lo riscrive, la pagina si ridisegna da sola. Qui non c'è nessun contenuto fisso
legato al caso, solo la forma.

Il messaggio da far passare: l'AI propone, un informatico rivede e firma. Ne risponde chi firma.
"""

from __future__ import annotations

from html import escape

from nicegui import ui

from .. import cofano as cf
from . import tema

COLORE_SEZIONE = {"visione": "var(--violet)", "capacita": "var(--orange)", "limiti": "var(--ok)"}
ICONA_DEST = {"prompt": "notes", "codice": "lock", "architettura": "account_tree", "umano": "person"}
COLORE_DEST = {"prompt": "var(--ink-3)", "codice": "var(--violet)", "architettura": "var(--orange)", "umano": "var(--warn)"}
ETICHETTA_RISCHIO = {"alto": "se è sbagliata fa danni", "medio": "da guardare bene", "basso": "a basso rischio"}
VERSIONE_FIRME = {"n": 0}

CSS = r"""
/* Tutto in rem: con html{font-size:clamp(...)} la pagina scala col proiettore e sta in una schermata 16:9. */
.cf-wrap{padding:.7rem 1.6rem .7rem;display:flex;flex-direction:column;gap:.9rem;width:100%;
  height:calc(100vh - 4.4rem);min-height:34rem}
/* il percorso in quattro tappe: una striscia bassa, numero a sinistra e testo a destra */
.cf-flow{display:grid;grid-template-columns:1fr 1.6rem 1fr 1.6rem 1fr 1.6rem 1.2fr;align-items:stretch}
.cf-step{background:var(--card);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow);
  padding:.4rem 1rem;display:flex;align-items:center;gap:.8rem;min-width:0}
.cf-step .n{font-size:2rem;font-weight:300;letter-spacing:-.03em;line-height:1;font-variant-numeric:tabular-nums;white-space:nowrap}
.cf-step .tx{display:flex;flex-direction:column;gap:.1rem;min-width:0;flex:1}
.cf-step .label{font-size:.75rem}
.cf-step .t{font-weight:600;font-size:1.02rem;line-height:1.2}
.cf-step.ai{background:var(--night);color:#fff;border-color:var(--night)}
.cf-step.firma{border:2px solid var(--orange);background:linear-gradient(180deg,#fff,var(--orange-soft))}
.cf-step.firma .n{color:var(--orange-ink);font-weight:500}
.cf-step.firma .n small{font-size:1.2rem;color:var(--ink-3);font-weight:400}
.cf-arrow{display:grid;place-items:center;color:var(--ink-3);font-size:1.2rem}
.cf-bar{height:.4rem;border-radius:1rem;background:color-mix(in srgb,var(--orange) 15%,white);overflow:hidden;margin-top:.35rem}
.cf-bar i{display:block;height:100%;background:linear-gradient(90deg,var(--orange),var(--violet));transition:width .5s}
/* la mappa: sezioni × destinazioni, riempie l'altezza che resta */
.cf-map{flex:1;min-height:0;display:grid;grid-template-columns:8.5rem repeat(4,minmax(0,1fr));
  grid-template-rows:auto repeat(3,minmax(min-content,1fr));gap:.45rem .8rem}
.cf-ag{display:flex;flex-direction:column;justify-content:flex-end;gap:.3rem;padding-bottom:.4rem}
.cf-ag b{font-size:1rem;line-height:1.2}
.cf-ag .badge{font-size:.72rem;align-self:flex-start;white-space:normal;line-height:1.3;padding:2px 9px;max-width:100%}
.cf-dh{padding:0 .2rem .4rem;display:flex;flex-direction:column;gap:.1rem;border-bottom:3px solid var(--c);justify-content:flex-end;min-width:0}
.cf-dh b{font-size:1.08rem;display:flex;align-items:center;gap:.4rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cf-dh b .material-icons{font-size:1.2rem;color:var(--c)}
.cf-dh span{font-size:.85rem;color:var(--ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cf-sh{border-radius:var(--r);padding:.8rem 1rem;background:var(--card);border:1px solid var(--line);
  border-left:.4rem solid var(--c);display:flex;flex-direction:column;justify-content:center;gap:.2rem}
.cf-sh span{font-size:.75rem;color:var(--c);font-weight:700;text-transform:uppercase;letter-spacing:.12em}
.cf-sh b{font-size:1.1rem;line-height:1.2}
.cf-cell{border-radius:var(--r);background:color-mix(in srgb,var(--paper-2) 45%,transparent);padding:.5rem;
  display:flex;flex-direction:column;justify-content:center;gap:.4rem}
.cf-cell.vuota{background:none;border:1.5px dashed color-mix(in srgb,var(--line) 80%,transparent)}
.cf-chip{cursor:pointer;background:var(--card);border:1px solid var(--line);border-left:.3rem solid var(--c);
  border-radius:.8rem;padding:.5rem .8rem;display:flex;flex-direction:column;gap:.3rem;box-shadow:var(--shadow);
  transition:transform .2s,box-shadow .2s}
.cf-chip:hover{transform:translateY(-2px);box-shadow:0 2px 4px rgba(0,18,26,.05),0 16px 32px -14px rgba(90,31,184,.35)}
.cf-chip .tt{font-weight:600;font-size:1rem;line-height:1.2;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.cf-chip .mm{display:flex;gap:.25rem .7rem;align-items:center;font-size:.85rem;color:var(--ink-2);flex-wrap:wrap}
.cf-chip .mm>span{white-space:nowrap}
.cf-chip.firmata{background:var(--ok-soft);border-color:color-mix(in srgb,var(--ok) 35%,white)}
.cf-chip.rimandata{background:var(--err-soft)}
.cf-voci{font-weight:600;color:var(--ink)}
.cf-r{display:inline-flex;align-items:center;gap:.3rem}
.cf-r::before{content:"";width:.55rem;height:.55rem;border-radius:50%;background:var(--rc)}
.r-alto{--rc:var(--err)} .r-medio{--rc:var(--warn)} .r-basso{--rc:var(--ok)}
.cf-st{margin-left:auto;font-weight:600;white-space:nowrap}
.cf-st.ok{color:var(--ok)} .cf-st.no{color:var(--err)} .cf-st.da{color:var(--ink-3);font-weight:500}
.cf-err{background:var(--err-soft);color:var(--err);border-radius:12px;padding:10px 14px;font-size:.9rem}
/* dettaglio */
.cf-dlg{width:min(68rem,94vw);max-width:none !important;max-height:94vh;border-radius:22px !important;padding:0 !important;overflow:auto}
.cf-dtop{background:var(--night);color:#fff;padding:1rem 1.4rem;display:flex;flex-direction:column;gap:.4rem}
.cf-dtop h2{font-size:1.6rem;font-weight:500;letter-spacing:-.015em;margin:0;line-height:1.2}
.cf-path{display:flex;align-items:center;gap:.5rem;font-size:.9rem;color:var(--on-night)}
.cf-path .x{padding:2px 10px;border-radius:999px;background:var(--night-2);border:1px solid #1C2B36}
.cf-dgrid{display:grid;grid-template-columns:minmax(0,.8fr) 2rem minmax(0,1fr);gap:.6rem;align-items:stretch;padding:1rem 1.4rem 0}
.cf-q{display:flex;flex-direction:column;gap:.5rem}
.cf-q .bub{align-self:flex-start;background:var(--paper);border:1px solid var(--line);border-radius:16px 16px 16px 4px;padding:.5rem .8rem;font-size:1rem;font-style:italic}
.cf-why{background:var(--violet-soft);border-radius:16px;padding:.8rem 1rem;display:flex;flex-direction:column;gap:.4rem}
.cf-why p{margin:0;font-size:1.05rem;line-height:1.45}
.cf-diff{margin:.9rem 1.4rem 0;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:#fbfcfd}
.cf-diff .hd{display:flex;justify-content:space-between;padding:.4rem .8rem;background:var(--paper-2);font-family:var(--f-mono);font-size:.85rem;color:var(--ink-2)}
.cf-diff pre{font-variant-ligatures:none;margin:0;padding:.5rem 0;font-family:var(--f-mono);font-size:.88rem;line-height:1.55;overflow:auto;max-height:13rem}
.cf-diff pre div{padding:0 .8rem;white-space:pre}
.cf-diff .a{background:#E6F4EA;color:#14532D} .cf-diff .a::before{content:"+ ";color:var(--ok)}
.cf-diff .t{background:#FDECEA;color:#7F1D1D;text-decoration:line-through;text-decoration-color:rgba(180,35,24,.35)} .cf-diff .t::before{content:"− ";color:var(--err)}
.cf-diff .u{color:var(--ink-2)} .cf-diff .u::before{content:"  "}
.cf-diff .s{color:var(--ink-3);text-align:center;background:var(--paper)}
.cf-rev{margin:.9rem 1.4rem 1.1rem;border:2px solid var(--orange);border-radius:16px;padding:.8rem 1rem;display:flex;flex-direction:column;gap:.25rem;background:linear-gradient(180deg,#fff,color-mix(in srgb,var(--orange-soft) 50%,white))}
.cf-rev .q-checkbox__label{font-size:1rem}
"""


def _stato(m: cf.Modifica) -> tuple[str, str, str]:
    s = cf.FIRME.get(m.id)
    if s == "firmata":
        return "firmata", "ok", "✓ firmata"
    if s == "rimandata":
        return "rimandata", "no", "↺ all'AI"
    return "", "da", ""


def _righe_html(m: cf.Modifica) -> str:
    classi = {"+": "a", "-": "t", " ": "u", "@": "s"}
    return "".join(f"<div class='{classi[t]}'>{escape(r) or '&nbsp;'}</div>" for t, r in m.righe_diff())


class PaginaCofano:
    def __init__(self) -> None:
        self.dati = cf.carica()
        self._viste = (cf.versione(), VERSIONE_FIRME["n"])
        with ui.column().classes("cf-wrap"):
            self.errori = ui.column().classes("w-full gap-2")
            self.flusso = ui.html("", sanitize=False).classes("w-full")
            self.mappa = ui.element("div").classes("cf-map w-full")
        self.disegna()
        ui.timer(1.0, self._controlla)

    # ------------------------------------------------------------ aggiornamento

    def _controlla(self) -> None:
        ora = (cf.versione(), VERSIONE_FIRME["n"])
        if ora != self._viste:
            if ora[0] != self._viste[0]:
                self.dati = cf.carica()
                ui.notify("Comportamento rigenerato: pagina aggiornata", type="info")
            self._viste = ora
            self.disegna()

    def disegna(self) -> None:
        d = self.dati
        self.errori.clear()
        self.errori.set_visibility(bool(d.errori))
        with self.errori:
            for e in d.errori:
                ui.html(f"<div class='cf-err'>⚠ cofano.json: {escape(e)}</div>", sanitize=False).classes("w-full")
        self.flusso.content = self._flusso_html()
        self._mappa()

    def _flusso_html(self) -> str:
        d = self.dati
        tot = len(d.modifiche)
        firmate = sum(cf.FIRME.get(m.id) == "firmata" for m in d.modifiche)
        codice = sum(m.diventa in ("codice", "architettura") for m in d.modifiche)
        perc = round(100 * firmate / tot) if tot else 0
        freccia = "<div class='cf-arrow'>→</div>"

        def tappa(classe: str, n: str, etichetta: str, testo: str, extra: str = "", stile: str = "") -> str:
            return (f"<div class='cf-step {classe}'><div class='n'>{n}</div><div class='tx'>"
                    f"<div class='label' style='{stile}'>{etichetta}</div><div class='t'>{testo}</div>{extra}</div></div>")

        return (
            "<div class='cf-flow'>"
            + tappa("", str(d.risposte), "Voi", "risposte al form") + freccia
            + tappa("ai", "3", "AI", "testi condensati", stile="color:var(--on-night-2)") + freccia
            + tappa("", str(tot), "Proposta", f"modifiche, {codice} nel codice") + freccia
            + tappa("firma", f"{firmate}<small>/{tot}</small>", "Un informatico", "firma e ne risponde",
                    f"<div class='cf-bar'><i style='width:{perc}%'></i></div>", "color:var(--orange-ink)")
            + "</div>"
        )

    def _mappa(self) -> None:
        d = self.dati
        self.mappa.clear()
        with self.mappa:
            sorgente = escape(d.titolo or "")
            badge = ("<span class='badge b-warn'>dati di esempio</span>" if d.fonte == "esempio"
                     else f"<span class='badge b-form'>{escape(d.fonte)}</span>")
            ui.html(f"<div class='cf-ag'><b>{sorgente}</b>{badge}</div>", sanitize=False).style("height:100%")
            for dest, (nome, sotto, spiega) in cf.DESTINAZIONI.items():
                ui.html(f"<div class='cf-dh' style='--c:{COLORE_DEST[dest]}'>"
                        f"<b><span class='material-icons'>{ICONA_DEST[dest]}</span>{escape(nome)}</b>"
                        f"<span>{escape(sotto)}</span></div>", sanitize=False).tooltip(spiega).style("display:grid")
            for sez, (titolo, fase) in cf.SEZIONI.items():
                colore = COLORE_SEZIONE[sez]
                ui.html(f"<div class='cf-sh' style='--c:{colore}'><span>{fase}</span>"
                        f"<b>{escape(titolo)}</b></div>", sanitize=False).style("display:grid")
                for dest in cf.DESTINAZIONI:
                    voci = d.per(sez, dest)
                    with ui.element("div").classes("cf-cell" + ("" if voci else " vuota")):
                        for m in voci:
                            self._chip(m, colore)

    def _chip(self, m: cf.Modifica, colore: str) -> None:
        classe, st_classe, st_testo = _stato(m)
        html = (f"<div class='tt'>{escape(m.titolo)}</div><div class='mm'>"
                f"<span class='cf-voci' title='{m.voci} risposte lo dicono'>👥 {m.voci}</span>"
                f"<span class='cf-r r-{m.rischio}'>rischio {m.rischio}</span>"
                + (f"<span class='cf-st {st_classe}'>{st_testo}</span>" if st_testo else "") + "</div>")
        el = ui.html(html, sanitize=False).classes(f"cf-chip {classe}").style(f"--c:{colore}")
        el.on("click", lambda m=m: self.apri(m))

    # ------------------------------------------------------------ dettaglio

    def apri(self, m: cf.Modifica) -> None:
        sez, fase = cf.SEZIONI[m.sezione]
        nome_d, sotto_d, spiega_d = cf.DESTINAZIONI[m.diventa]
        colore = COLORE_SEZIONE[m.sezione]
        with ui.dialog() as dlg, ui.card().classes("cf-dlg gap-0"):
            ui.html(
                "<div class='cf-dtop'>"
                f"<div class='cf-path'><span class='x' style='border-left:4px solid {colore}'>{fase} · {escape(sez)}</span>"
                f"→<span class='x' style='border-left:4px solid {COLORE_DEST[m.diventa]}'>{escape(nome_d)}</span>"
                f"<span class='cf-r r-{m.rischio}' style='margin-left:auto'>rischio {m.rischio}: "
                f"{ETICHETTA_RISCHIO.get(m.rischio, '')}</span></div>"
                f"<h2>{escape(m.titolo)}</h2></div>", sanitize=False).classes("w-full")
            citazioni = "".join(f"<div class='bub'>«{escape(c)}»</div>" for c in m.citazioni[:3])
            altre = max(m.voci - len(m.citazioni[:3]), 0)
            ui.html(
                "<div class='cf-dgrid'>"
                f"<div class='cf-q'><span class='label'>Cosa avete scritto</span>{citazioni}"
                + (f"<span style='font-size:.9rem;color:var(--ink-2)'>e altre {altre} "
                   f"{'risposta simile' if altre == 1 else 'risposte simili'}</span>" if altre else "") + "</div>"
                "<div class='cf-arrow' style='font-size:1.8rem'>→</div>"
                f"<div class='cf-why'><span class='label' style='color:var(--violet-ink)'>Cosa ha deciso l'AI, e perché</span>"
                f"<p><b>{escape(nome_d)}</b> ({escape(sotto_d)}). {escape(m.perche)}</p>"
                f"<span style='font-size:.9rem;color:var(--ink-2)'>{escape(spiega_d)}</span></div>"
                "</div>", sanitize=False).classes("w-full")
            if m.dopo:
                piu, meno = m.conteggio()
                ui.html(
                    f"<div class='cf-diff'><div class='hd'><span>{escape(m.file)}</span>"
                    f"<span><span style='color:var(--ok)'>+{piu}</span> <span style='color:var(--err)'>−{meno}</span>"
                    " · già applicata dall'AI, da firmare</span></div>"
                    f"<pre>{_righe_html(m)}</pre></div>", sanitize=False).classes("w-full")
            with ui.column().classes("cf-rev gap-1"):
                ui.html("<span class='label' style='color:var(--orange-ink)'>Prima di firmare, controlla</span>",
                        sanitize=False)
                caselle = [ui.checkbox(v).props("dense color=orange") for v in m.verifica]
                with ui.row().classes("w-full items-center gap-3 pt-2"):
                    ui.html("<span style='font-size:.95rem;color:var(--ink-2)'>Firmando dichiari di aver capito "
                            "cosa cambia. Se va in produzione e sbaglia, <b>ne rispondi tu</b>, non l'AI.</span>",
                            sanitize=False).classes("grow")
                    ui.button("Rimanda all'AI", icon="undo",
                              on_click=lambda: self._firma(m, "rimandata", dlg)).props("flat no-caps color=negative")
                    firma = ui.button("Firmo io: ne rispondo", icon="draw",
                                      on_click=lambda: self._firma(m, "firmata", dlg)).props("unelevated no-caps color=orange")

                    def abilita() -> None:
                        firma.enabled = all(c.value for c in caselle)

                    for c in caselle:
                        c.on_value_change(abilita)
                    abilita()
                    if cf.FIRME.get(m.id) == "firmata":
                        for c in caselle:
                            c.value = True
        dlg.open()

    def _firma(self, m: cf.Modifica, esito: str, dlg) -> None:
        cf.FIRME[m.id] = esito
        VERSIONE_FIRME["n"] += 1
        dlg.close()
        self._viste = (self._viste[0], VERSIONE_FIRME["n"])
        self.disegna()
        ui.notify("Firmata: ora è anche tua." if esito == "firmata" else "Rimandata all'AI, con le tue domande.",
                  type="positive" if esito == "firmata" else "warning")


def azzera_firme() -> None:
    cf.FIRME.clear()
    VERSIONE_FIRME["n"] += 1


@ui.page("/cofano")
def pagina_cofano() -> None:
    tema.applica()
    ui.add_css(CSS)
    ui.page_title("Enigma Lab · sotto il cofano")
    with ui.row().classes("testata no-wrap"):
        with ui.column().classes("gap-0"):
            ui.html("<div class='eyebrow'><b>05</b> / Diamogli vita · sotto il cofano</div>", sanitize=False)
            ui.html("<h1>Dalle vostre parole <em class='k'>al codice</em></h1>", sanitize=False)
        ui.space()
        ui.button("Azzera firme", icon="restart_alt", on_click=azzera_firme).props("flat no-caps color=white dense")
        ui.button("Banco di prova", icon="arrow_back", on_click=lambda: ui.navigate.to("/")).props(
            "outline no-caps color=white dense")
    PaginaCofano()
