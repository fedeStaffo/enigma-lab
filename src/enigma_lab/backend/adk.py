"""L'agente vero, in ADK (Google Agent Development Kit) con Gemini.

Produce gli stessi passi del backend finto, quindi l'interfaccia non cambia:

- un `Agent` con gli strumenti di strumenti.py così come sono (ADK li trasforma da solo in
  functionDeclaration) e un'`instruction` che rilegge `prompt_di_sistema()` a ogni chiamata:
  se si modifica il comportamento dalla scheda Comportamento, vale dal messaggio dopo;
- un `Runner` con sessioni in memoria: una sessione ADK per ogni chat, così «ora di punta»
  con più chat in parallelo funziona e ognuna ha la sua storia;
- gli eventi di ADK diventano i passi chiamata_strumento / risultato_strumento / testo;
- i callback before_model_callback / after_model_callback copiano richieste e risposte
  grezze (nel formato JSON di Gemini: contents, candidates, usageMetadata) per la scheda Debug.

Variabili d'ambiente: GOOGLE_API_KEY (obbligatoria), ENIGMA_MODELLO (default gemini-3.5-flash),
ENIGMA_PENSIERO (livello di ragionamento di Gemini 3, default LOW).
Il modello locale (Ollama via LiteLLM) non è ancora collegato.
"""

from __future__ import annotations

import os
import uuid
from collections import defaultdict
from typing import Any, AsyncIterator

from ..istruzioni import prompt_di_sistema
from ..stato import Sessione, cronometro
from ..strumenti import SESSIONE_CORRENTE, STRUMENTI
from . import Passo

MODELLO = os.environ.get("ENIGMA_MODELLO", "gemini-3.5-flash")  # 3-4 volte più veloce del 3.8, stessi esiti nelle prove
PENSIERO = os.environ.get("ENIGMA_PENSIERO", "LOW")  # quanto ragiona Gemini 3: MINIMAL, LOW, MEDIUM, HIGH
MAX_TOKEN_RISPOSTA = 2048  # tetto per ogni risposta del modello (pensiero compreso)
MAX_CHIAMATE_PER_TURNO = 12  # chiamate al modello in un turno: ferma i giri a vuoto
MAX_TURNI_PER_CHAT = 40  # oltre, si apre una chat nuova (costi e contesto restano piccoli)
APP = "enigma_lab"
UTENTE = "aula"


def _json(oggetto: Any) -> Any:
    """Un oggetto di google.genai in JSON con i nomi di Gemini (camelCase), senza firme del pensiero."""
    if oggetto is None:
        return None
    if isinstance(oggetto, list):
        return [_json(x) for x in oggetto]
    if isinstance(oggetto, str):
        return oggetto
    dati = oggetto.model_dump(mode="json", by_alias=True, exclude_none=True)
    return _senza_firme(dati)


def _senza_firme(dati: Any) -> Any:
    if isinstance(dati, dict):
        return {k: _senza_firme(v) for k, v in dati.items() if k not in ("thoughtSignature", "thought_signature")}
    if isinstance(dati, list):
        return [_senza_firme(x) for x in dati]
    return dati


def _testo(contenuto) -> str:
    if contenuto is None or not contenuto.parts:
        return ""
    return "".join(p.text for p in contenuto.parts if p.text and not p.thought).strip()


def messaggio_errore(e: Exception) -> str:
    """L'errore del modello detto in modo che si capisca dal proiettore."""
    testo = str(e)
    if "429" in testo or "RESOURCE_EXHAUSTED" in testo:
        return "Gemini dice che abbiamo superato la quota (troppe richieste). Aspetta qualche secondo e riprova."
    if "API key" in testo or "401" in testo or "403" in testo or "PERMISSION_DENIED" in testo:
        return "La chiave di Gemini non è valida o non ha i permessi (GOOGLE_API_KEY)."
    if "503" in testo or "UNAVAILABLE" in testo or "overloaded" in testo.lower():
        return "Gemini è sovraccarico in questo momento. Riprova tra poco."
    return f"Errore del modello: {type(e).__name__}: {testo[:300]}"


class BackendAdk:
    def __init__(self, chiave: str = "adk-gemini") -> None:
        self.chiave = chiave
        self.etichetta = "ADK + Gemini"
        self.pronto = chiave == "adk-gemini" and bool(os.environ.get("GOOGLE_API_KEY"))
        self._passi: dict[str, list[Passo]] = defaultdict(list)  # per sessione ADK: debug in attesa
        self._inizio: dict[str, float] = {}
        self._runner = None
        self._sessioni = None

    # ------------------------------------------------------------ costruzione (pigra)

    def _prepara(self) -> None:
        if self._runner is not None:
            return
        from google.adk.agents import Agent
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from google.genai import types

        config = types.GenerateContentConfig(max_output_tokens=MAX_TOKEN_RISPOSTA, temperature=0.4)
        if MODELLO.startswith("gemini-3"):
            config.thinking_config = types.ThinkingConfig(thinking_level=PENSIERO)  # risposte rapide in aula
        agente = Agent(
            name="custode",
            model=MODELLO,
            description="L'assistente di Enigma Lab: consiglia stanze, controlla orari, prenota.",
            instruction=lambda _ctx: prompt_di_sistema(),  # si rilegge a ogni chiamata
            tools=list(STRUMENTI.values()),
            generate_content_config=config,
            before_model_callback=self._prima_del_modello,
            after_model_callback=self._dopo_il_modello,
            before_tool_callback=self._prima_dello_strumento,
        )
        self._sessioni = InMemorySessionService()
        self._runner = Runner(agent=agente, app_name=APP, session_service=self._sessioni)

    # ------------------------------------------------------------ callback (per la scheda Debug)

    def _prima_del_modello(self, callback_context, llm_request):
        sid = callback_context.session.id
        cfg = llm_request.config
        istruzione = cfg.system_instruction if cfg else None
        richiesta = {
            "model": llm_request.model or MODELLO,
            "systemInstruction": {"parts": [{"text": istruzione}]} if isinstance(istruzione, str) else _json(istruzione),
            "tools": [{"functionDeclarations": [d for t in (cfg.tools or []) for d in (_json(t).get("functionDeclarations") or [])]}]
            if cfg else [],
            "contents": _json(llm_request.contents),
        }
        self._passi[sid].append(Passo("richiesta_modello", richiesta))
        self._inizio[sid] = cronometro()
        return None

    def _dopo_il_modello(self, callback_context, llm_response):
        sid = callback_context.session.id
        ms = int((cronometro() - self._inizio.pop(sid, cronometro())) * 1000)
        risposta: dict[str, Any] = {
            "candidates": [{
                "content": _json(llm_response.content) or {"role": "model", "parts": []},
                "finishReason": str(llm_response.finish_reason.value) if llm_response.finish_reason else None,
            }],
            "modelVersion": llm_response.model_version,
        }
        if llm_response.usage_metadata:
            risposta["usageMetadata"] = _json(llm_response.usage_metadata)
        if llm_response.error_message:
            risposta["errore"] = llm_response.error_message
        risposta["candidates"][0]["content"].setdefault("parts", [])
        self._passi[sid].append(Passo("risposta_modello", risposta, ms))
        return None

    def _prima_dello_strumento(self, tool, args, tool_context):
        # la chat da cui arriva la prenotazione (serve al calendario per colorarla)
        SESSIONE_CORRENTE.set(tool_context.state.get("chat"))
        return None

    def _svuota(self, sid: str):
        while self._passi[sid]:
            yield self._passi[sid].pop(0)

    # ------------------------------------------------------------ il turno

    async def _sessione_adk(self, sessione: Sessione) -> str:
        sid = sessione.memoria.get("adk_sessione")
        if sid is None:
            sid = f"{sessione.id}-{uuid.uuid4().hex[:6]}"  # dopo «Azzera» gli id delle chat ripartono da 1
            await self._sessioni.create_session(app_name=APP, user_id=UTENTE, session_id=sid,
                                                state={"chat": sessione.id})
            sessione.memoria["adk_sessione"] = sid
        return sid

    async def turno(self, sessione: Sessione, testo: str) -> AsyncIterator[Passo]:
        if self.chiave != "adk-gemini":
            yield Passo("errore", {"messaggio": f"Il backend «{self.chiave}» non è ancora collegato. Usa ADK + Gemini o il mock."})
            return
        if not os.environ.get("GOOGLE_API_KEY"):
            yield Passo("errore", {"messaggio": "Manca GOOGLE_API_KEY: avvia con `uv run --env-file .env enigma-lab`."})
            return
        if sessione.turni > MAX_TURNI_PER_CHAT:
            yield Passo("errore", {"messaggio": f"Questa chat ha superato {MAX_TURNI_PER_CHAT} messaggi: aprine una nuova."})
            return
        self._prepara()
        from google.adk.agents.run_config import RunConfig
        from google.genai import types

        SESSIONE_CORRENTE.set(sessione.id)
        sid = await self._sessione_adk(sessione)
        self._passi[sid].clear()
        sessione.storia.append({"role": "user", "parts": [{"text": testo}]})
        inizio_strumenti: dict[str, float] = {}
        finale = ""
        try:
            async for evento in self._runner.run_async(
                user_id=UTENTE, session_id=sid,
                new_message=types.Content(role="user", parts=[types.Part(text=testo)]),
                run_config=RunConfig(max_llm_calls=MAX_CHIAMATE_PER_TURNO),
            ):
                for passo in self._svuota(sid):
                    yield passo
                if evento.error_message:
                    yield Passo("errore", {"messaggio": f"Gemini: {evento.error_message}"})
                for chiamata in evento.get_function_calls():
                    inizio_strumenti[chiamata.id or chiamata.name] = cronometro()
                    yield Passo("chiamata_strumento", {"nome": chiamata.name, "argomenti": dict(chiamata.args or {})})
                for risposta in evento.get_function_responses():
                    t0 = inizio_strumenti.pop(risposta.id or risposta.name, None)
                    ms = int((cronometro() - t0) * 1000) if t0 else None
                    risultato = risposta.response or {}
                    if set(risultato) == {"result"} and isinstance(risultato["result"], dict):
                        risultato = risultato["result"]
                    yield Passo("risultato_strumento", {"nome": risposta.name, "risultato": risultato}, ms)
                if evento.author == "custode" and evento.is_final_response():
                    finale = _testo(evento.content) or finale
        except Exception as e:  # quota, rete, chiave: meglio un messaggio chiaro in chat
            for passo in self._svuota(sid):
                yield passo
            yield Passo("errore", {"messaggio": messaggio_errore(e)})
            return
        for passo in self._svuota(sid):
            yield passo
        if not finale:
            finale = "Scusa, non sono riuscito a rispondere. Puoi riformulare?"
        sessione.storia.append({"role": "model", "parts": [{"text": finale}]})
        yield Passo("testo", {"testo": finale})
