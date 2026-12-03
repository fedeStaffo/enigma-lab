# Enigma Lab

Un agente AI che fa da assistente in chat per **Enigma Lab**, un'escape room (immaginaria) nel centro di Ancona:
consiglia la stanza giusta, controlla gli orari liberi, prenota, sposta e disdice le partite.

È la demo della lezione «Come si progetta un agente?» (Università Politecnica delle Marche, 4 dicembre 2026):
dall'analisi del caso d'uso all'agente che funziona.

- **Agente:** [Google ADK](https://google.github.io/adk-docs/) con Gemini.
- **Interfaccia:** [NiceGUI](https://nicegui.io/): chat, calendario delle prenotazioni, comportamento, strumenti, debug.
- **Istruzioni:** sette sezioni in Markdown, l'identikit dell'agente, che messe in fila diventano il prompt di sistema.
- **Regole che non cedono:** dentro gli strumenti, in Python. Il modello può sbagliare, il codice no.

## Avvio

Serve [uv](https://docs.astral.sh/uv/) e una chiave di [Google AI Studio](https://aistudio.google.com/apikey).

```bash
cp .env.example .env        # poi inserire GOOGLE_API_KEY
uv sync
uv run --env-file .env enigma-lab
```

Si apre su http://127.0.0.1:8080. Senza chiave si può provare l'interfaccia con risposte finte:
`ENIGMA_BACKEND=mock` nel file `.env`.

## Cosa c'è nell'interfaccia

| Parte | Cosa fa |
|---|---|
| **Chat** (sinistra) | Una scheda per ogni cliente, indipendenti tra loro. Il pulsante **?** propone domande di prova; «Ora di punta» fa scrivere più clienti insieme |
| **Calendario** | Le prenotazioni delle tre stanze, da chat, telefono e sito, aggiornate in tempo reale |
| **Comportamento** | Le sette sezioni dell'identikit, modificabili al volo, e il prompt di sistema che ne risulta |
| **Strumenti** | Gli 8 strumenti, con le regole nel codice e la dichiarazione JSON che arriva a Gemini |
| **Debug** | Tutto quello che va e torna dal modello: richieste, risposte, chiamate agli strumenti, tempi, token |
| **Sotto il cofano** (`/cofano`) | Cosa è rimasto testo, cosa è diventato codice, cosa cambia l'architettura e cosa resta a una persona |

## Gli strumenti

| Strumento | Regole controllate dal codice |
|---|---|
| `oggi()` | (le date non le calcola il modello) |
| `cerca_stanze(giocatori, genere)` | |
| `controlla_disponibilita(giorno, stanza)` | giorni di apertura, 24 ore di anticipo |
| `prenota(stanza, giorno, ora, giocatori, nome, eta_minima, adulto_presente)` | numero di giocatori, 24 ore di anticipo, sotto i 14 anni con un adulto, niente doppioni, orari validi |
| `cerca_prenotazione(nome_o_codice)` | niente ricerche troppo generiche (privacy) |
| `sposta_prenotazione(codice, nuovo_giorno, nuova_ora)` | fino a 24 ore prima |
| `disdici_prenotazione(codice)` | fino a 24 ore prima |
| `passa_allo_staff(motivo, riepilogo)` | |

Le soluzioni delle stanze non ci sono, apposta: quello che l'agente non ha, non lo può rivelare.

## Struttura

```
src/enigma_lab/
  istruzioni/       le sette sezioni del prompt (Markdown) e cofano.json
  strumenti.py      gli strumenti e le regole che non cedono
  dominio.py        stanze, orari, prezzi e il gestionale delle prenotazioni
  backend/adk.py    l'agente: Agent e Runner di ADK, con Gemini
  backend/mock.py   risposte finte, senza modello
  ui/               interfaccia NiceGUI
```

## Autori

- **Simone Guardati**, [@pistocop](https://github.com/pistocop)
- **Federico Staffolani**, [@fedeStaffo](https://github.com/fedeStaffo)
- **Davide Pio Santangelo**
