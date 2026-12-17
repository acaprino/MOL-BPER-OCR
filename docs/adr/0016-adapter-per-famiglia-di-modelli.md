# 0016 — Configurazione, prompt e adapter dei provider VLM

**Accettata il 2026-09-29 · Aggiornata il 2026-12-17**  
Assorbe 0021 e 0047 accettate. Implementata per CLI e GUI Tkinter.

## Contesto

Caricare le variabili dopo l’import del motore lasciava i selettori sui valori iniziali. Controlli sparsi sul nome scartavano senza avviso il livello di ragionamento dei Gemini 3. Un segnaposto errato poteva emergere solo durante un retry. Le tre scelte devono essere risolte prima del batch.

## Decisione

- `gui_app.py` carica dotenv prima del motore, senza sovrascrivere l’ambiente già esportato. I selettori partono da `LLM_PROVIDER` e `LLM_MODEL` effettivi. Il menu dei suggerimenti non sostituisce un nome configurato fuori lista. La configurazione dell’esecuzione resta separata dalle modifiche successive della GUI.
- `src/prompt_store.py` valida parti e segnaposto dei file `prompts/*.json` contro `CATALOG`. Con `PROMPTS_DIR` esplicito l’errore interrompe il caricamento. Altrimenti si usa il primo catalogo interamente valido. `catalog_source()` espone l’origine. Tutti i worker leggono la stessa copia in memoria. I metadati delle pagine del desktop sono asset distinti.
- `adapter_for` in `model_adapters.py` risolve per primo prefisso compatibile, con le famiglie specifiche prima del caso generale. Famiglia sconosciuta o provider incoerente interrompono la creazione. `llm_factory.py` risolve chiave e provider. `vlm_client.py` delega l’output e costruisce una sola volta `_meta`.

| Famiglia | Risposta e ragionamento |
|---|---|
| GPT, o1, o3, o4 | `with_structured_output`, nessuna conversione automatica in `reasoning_effort` |
| Gemini 1.5 | `json_mode` con schema |
| Gemini 3 | JSON validato con Pydantic e `thinking_level` |
| Altri Gemini | JSON validato con Pydantic, nessuna traduzione in budget di token |

## Conseguenze e limiti

`LLM_THINKING_LEVEL` vuoto conserva il default. Sono validi low, medium e high. Un valore sconosciuto è errore, uno valido su famiglia senza supporto produce un avviso. Il riconoscimento per famiglia evita un elenco chiuso per versione. Disponibilità reale del modello, supporto dei parametri e prezzo restano da verificare separatamente. La [pipeline](0004-budget-retry-derivato-dalle-aree.md) può trasferire immagini al provider configurato. Queste opzioni non attivano servizi remoti sul desktop Qt.

[Configurazione](../10-configuration-guide.md) · [Factory](../../tests/test_llm_factory.py) · [Risposte](../../tests/test_vlm_call.py) · [Prompt](../../tests/test_prompt_store.py) · [GUI](../../tests/test_gui_config.py)
