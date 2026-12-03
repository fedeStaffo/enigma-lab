"""Look and feel delle slide della lezione: fondo carta, Poppins, viola e arancio, accenti in corsivo serif."""

from nicegui import ui

HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&family=Source+Serif+4:ital,wght@1,500&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
"""

CSS = r"""
:root{
  --paper:#F3F5F6; --paper-2:#E8EDF1; --card:#FFFFFF;
  --ink:#00121A; --ink-2:#4A546E; --ink-3:#6E7A93; --line:#D6DFE9;
  --violet:#873BFF; --violet-soft:#EFE6FF; --violet-ink:#5A1FB8;
  --orange:#FF7030; --orange-soft:#FFE8DC; --orange-ink:#C2451A;
  --night:#00121A; --night-2:#0B1E29; --on-night:#C8D2E4; --on-night-2:#8A93A8;
  --ok:#2F7A4D; --ok-soft:#E3F2E8; --warn:#A86A12; --warn-soft:#FBEFD9; --err:#B42318; --err-soft:#FDECEA;
  --f-sans:"Poppins","Avenir Next","Segoe UI",Arial,sans-serif;
  --f-serif:"Source Serif 4",Georgia,serif;
  --f-mono:"JetBrains Mono",ui-monospace,Menlo,monospace;
  --r:18px;
  --shadow:0 1px 2px rgba(0,18,26,.05),0 10px 30px -12px rgba(0,18,26,.18);
}
html,body{background:var(--paper);color:var(--ink);font-family:var(--f-sans);-webkit-font-smoothing:antialiased}
body::before{content:"";position:fixed;inset:0;pointer-events:none;opacity:.45;mix-blend-mode:multiply;z-index:0;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 0  0 0 0 0 0.07  0 0 0 0 0.1  0 0 0 .07 0'/></filter><rect width='160' height='160' filter='url(%23n)'/></svg>")}
.nicegui-content{padding:0;gap:0;position:relative;z-index:1}
em.k{font-family:var(--f-serif);font-style:italic;font-weight:500;color:var(--orange)}
em.v{font-family:var(--f-serif);font-style:italic;font-weight:500;color:var(--violet)}
.mono{font-family:var(--f-mono);font-size:.78rem}

/* testata */
.testata{background:var(--night);color:#fff;padding:14px 24px;width:100%;gap:24px;align-items:center}
.testata .eyebrow{font-size:.72rem;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--on-night-2)}
.testata .eyebrow b{color:var(--orange)}
.testata h1{font-size:1.55rem;font-weight:500;letter-spacing:-.02em;line-height:1.1;margin:0}
.pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 12px;font-size:.78rem;font-weight:500}
.pill-night{background:var(--night-2);color:var(--on-night);border:1px solid #1C2B36}

/* schede */
.card-d{background:var(--card);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow)}
.label{font-size:.7rem;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3)}
.badge{display:inline-block;border-radius:999px;padding:1px 9px;font-size:.68rem;font-weight:600;letter-spacing:.04em}
.b-form{background:var(--violet-soft);color:var(--violet-ink)}
.b-slide{background:var(--paper-2);color:var(--ink-2)}
.b-proposta{background:var(--orange-soft);color:var(--orange-ink)}
.b-ok{background:var(--ok-soft);color:var(--ok)}
.b-err{background:var(--err-soft);color:var(--err)}
.b-warn{background:var(--warn-soft);color:var(--warn)}

/* chat */
.chat-tabs .q-tab{border-radius:12px 12px 0 0;text-transform:none;font-weight:500;min-height:38px;padding:0 12px}
.chat-tabs .q-tab--active{background:var(--card)}
.bolla{max-width:86%;padding:10px 14px;border-radius:16px;line-height:1.45;font-size:.92rem}
.bolla p{margin:0}
.bolla-utente{align-self:flex-end;background:var(--night);color:#fff;border-bottom-right-radius:4px}
.bolla-agente{align-self:flex-start;background:var(--paper);border:1px solid var(--line);border-bottom-left-radius:4px}
.bolla-nota{align-self:center;background:var(--warn-soft);color:var(--warn);font-size:.8rem}
.passo{align-self:flex-start;max-width:92%;border-left:3px solid var(--violet);background:var(--violet-soft);
  border-radius:6px;padding:4px 10px;font-family:var(--f-mono);font-size:.72rem;color:var(--violet-ink)}
.passo.err{border-left-color:var(--err);background:var(--err-soft);color:var(--err)}
.passo .esito{color:var(--ink-2)}
.passo.err .esito{color:var(--err)}
.pensa{align-self:flex-start;color:var(--ink-3);font-size:.8rem;font-style:italic}

/* calendario */
.cal{display:grid;grid-template-columns:64px repeat(5,minmax(0,1fr));gap:8px}
.cal-h{font-size:.78rem;font-weight:600;color:var(--ink-2);padding:4px 2px;text-align:center;border-radius:10px}
.cal-h.oggi{background:var(--night);color:#fff}
.cal-ora{font-family:var(--f-mono);font-size:.8rem;color:var(--ink-2);display:flex;align-items:center;justify-content:center}
.cal-cella{display:flex;flex-direction:column;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:6px}
.slot{border-radius:7px;padding:3px 7px;font-size:.72rem;line-height:1.25;min-height:34px;display:flex;flex-direction:column;justify-content:center;overflow:hidden}
.slot .s-n{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.slot .s-d{color:var(--ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.slot.libero{border:1px dashed var(--line);color:var(--ink-3)}
.slot.bloccato{color:var(--ink-3);background:repeating-linear-gradient(135deg,var(--paper) 0 6px,var(--paper-2) 6px 12px)}
.slot.preso{border-left:4px solid var(--c);background:color-mix(in srgb,var(--c) 12%,white)}
.slot.nuovo{animation:lampo 1.2s ease-in-out 4;box-shadow:0 0 0 2px var(--orange)}
@keyframes lampo{50%{box-shadow:0 0 0 5px color-mix(in srgb,var(--orange) 35%,transparent)}}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--c)}

/* debug */
.ev{cursor:pointer;border-radius:8px;padding:5px 8px;font-size:.76rem;display:grid;grid-template-columns:54px 96px minmax(0,1fr) 46px;gap:8px;align-items:center}
.ev:hover{background:var(--paper)}
.ev.sel{background:var(--violet-soft)}
.ev .t{font-family:var(--f-mono);color:var(--ink-3);font-size:.7rem}
.ev .ms{font-family:var(--f-mono);color:var(--ink-3);font-size:.7rem;text-align:right}
.tipo-richiesta_modello{color:var(--ink-2)}
.tipo-risposta_modello{color:var(--violet-ink)}
.tipo-chiamata_strumento,.tipo-risultato_strumento{color:var(--orange-ink)}
.tipo-errore{color:var(--err)}
.stat{padding:10px 14px}
.stat .n{font-size:1.6rem;font-weight:500;letter-spacing:-.02em;line-height:1}
.q-textarea .q-field__native{font-size:.86rem;line-height:1.5}
.pannelli .q-tab-panel{padding:16px 20px}
.nicegui-code pre,.nicegui-code code{white-space:pre-wrap;word-break:break-word}
.pannelli-tabs .q-tab{text-transform:none;font-weight:500}

/* ---- modalità proiettore: tutto più grande, si legge dal fondo dell'aula ---- */
html{font-size:clamp(16px,1.2vw,23px)}
body{font-size:1rem}
.testata{padding:12px 24px}
.testata h1{font-size:1.6rem}
.pill{font-size:1rem;padding:6px 16px}
.pill-nome{background:var(--orange);color:var(--night);border:none;font-weight:600;font-size:1.1rem}
.testata .q-btn{font-size:1rem}
.pannelli-tabs .q-tab{min-height:44px}
.pannelli-tabs .q-tab__label{font-size:1.05rem}
.pannelli-tabs .q-tab__icon{font-size:1.4rem}
.bolla{font-size:1.05rem;line-height:1.5;max-width:92%}
.bolla-nota{font-size:.95rem}
.passo{font-size:.85rem;line-height:1.4;padding:6px 12px}
.pensa{font-size:1rem}
.chat-testa{font-size:1rem}
.q-field__native,.q-field__input{font-size:1.05rem}
.cal{grid-template-columns:4.2rem repeat(var(--giorni,5),minmax(0,1fr));gap:10px}
.cal-h{font-size:1.05rem;padding:6px 4px}
.cal-ora{font-size:1.05rem}
.cal-cella{padding:7px;gap:6px}
.slot{font-size:.9rem;min-height:2.6rem;padding:4px 9px}
.slot.libero,.slot.bloccato{flex-direction:row;justify-content:space-between;align-items:center;gap:6px;min-height:1.9rem}
.dot{width:.7rem;height:.7rem}
.label{font-size:.8rem}
.badge{font-size:.85rem;padding:2px 11px}
.ev{font-size:.9rem;grid-template-columns:6.5rem minmax(0,1fr) 3.8rem}
.stat{padding:8px 12px;flex:1 1 0;min-width:0}
.stat .label{font-size:.68rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ev .t,.ev .ms{font-size:.8rem}
.stat .n{font-size:1.6rem}
.mono{font-size:.85rem}
.nicegui-code{font-size:.85rem}
.sez{font-size:1.08rem;line-height:1.55}
.sez ul{margin:0;padding-left:1.2em}
.sez li{margin:.25em 0}
.sez p{margin:.3em 0}
.q-textarea .q-field__native{font-size:1rem}
.q-menu .q-item{font-size:1rem}
"""


def applica() -> None:
    ui.add_head_html(HEAD)
    ui.add_css(CSS)
    ui.colors(primary="#873BFF", secondary="#FF7030", accent="#00121A", positive="#2F7A4D", negative="#B42318")


def conferma(domanda: str, dettaglio: str, etichetta: str, azione) -> None:
    """Chiede conferma prima di un'azione che in aula non si può annullare."""
    from nicegui import ui

    with ui.dialog() as dlg, ui.card().classes("p-5 gap-3").style("max-width:440px"):
        ui.label(domanda).classes("text-lg font-medium")
        ui.label(dettaglio).classes("text-sm").style("color:var(--ink-2)")
        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Annulla", on_click=dlg.close).props("flat no-caps")

            def esegui() -> None:
                dlg.close()
                azione()

            ui.button(etichetta, on_click=esegui).props("unelevated no-caps color=negative")
    dlg.open()
