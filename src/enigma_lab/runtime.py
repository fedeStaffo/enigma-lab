"""Esegue un turno di chat: passa il messaggio al backend e registra ogni passo
nella chat (quello che vede l'utente) e nella traccia (quello che vede chi fa debug)."""

from __future__ import annotations

from .backend import Backend, crea
from .stato import STATO, Messaggio, Sessione

TITOLI = {
    "richiesta_modello": "→ modello",
    "risposta_modello": "← modello",
    "chiamata_strumento": "→ strumento",
    "risultato_strumento": "← strumento",
    "testo": "risposta finale",
    "errore": "errore",
}

BACKEND: dict[str, Backend] = {"attivo": crea()}


def usa_backend(chiave: str) -> None:
    BACKEND["attivo"] = crea(chiave)
    STATO.tocca()


def _titolo(tipo: str, dati: dict) -> str:
    """Titolo breve per la lista della scheda Debug."""
    if tipo == "risposta_modello":
        parti = dati["candidates"][0]["content"]["parts"]
        chiamate = [p["functionCall"]["name"] + "()" for p in parti if "functionCall" in p]
        return "← modello: " + (", ".join(chiamate) if chiamate else "testo")
    if tipo == "richiesta_modello":
        return f"→ modello ({len(dati.get('contents', []))} msg)"
    if tipo == "chiamata_strumento":
        return f"→ esegue {dati['nome']}"
    if tipo == "risultato_strumento":
        rifiutato = isinstance(dati.get("risultato"), dict) and dati["risultato"].get("errore")
        return f"← {dati['nome']}" + (" ✗ rifiutato" if rifiutato else " ✓")
    return TITOLI.get(tipo, tipo)


async def invia(sessione: Sessione, testo: str) -> None:
    testo = testo.strip()
    if not testo or sessione.occupata:
        return
    backend = BACKEND["attivo"]
    sessione.occupata = True
    sessione.turni += 1
    sessione.messaggi.append(Messaggio("utente", testo))
    STATO.tocca()
    try:
        async for passo in backend.turno(sessione, testo):
            STATO.registra(sessione, passo.tipo, _titolo(passo.tipo, passo.dati), passo.dati, passo.durata_ms)
            if passo.tipo == "chiamata_strumento":
                sessione.messaggi.append(Messaggio("strumento", nome=passo.dati["nome"], argomenti=passo.dati["argomenti"]))
            elif passo.tipo == "risultato_strumento":
                # Gemini può chiamare più strumenti insieme: il risultato va alla prima chiamata
                # con lo stesso nome ancora senza risposta
                in_corso = next((m for m in sessione.messaggi if m.ruolo == "strumento"
                                 and m.nome == passo.dati["nome"] and m.risultato is None), None)
                if in_corso is not None:
                    in_corso.risultato = passo.dati["risultato"]
            elif passo.tipo == "testo":
                sessione.messaggi.append(Messaggio("agente", passo.dati["testo"]))
            elif passo.tipo == "errore":
                sessione.messaggi.append(Messaggio("nota", passo.dati.get("messaggio", "errore")))
            STATO.tocca()
    except Exception as e:  # in una demo meglio vedere l'errore in chat che perdere la sessione
        STATO.registra(sessione, "errore", f"errore: {type(e).__name__}", {"messaggio": repr(e)})
        sessione.messaggi.append(Messaggio("nota", f"Errore del backend: {e!r}"))
    finally:
        sessione.occupata = False
        STATO.tocca()
