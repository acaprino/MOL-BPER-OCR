# 0047 — Configurazione, provider e prompt di CLI e Tkinter

**Stato** · Accettata  
**Origine** · 03/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0016, 0021

## Motivazione e scelta

Le opzioni sono lette prima di importare il motore. Un catalogo validato all’avvio e un adapter per famiglia tengono separati il contenuto della richiesta e i parametri accettati dal provider.

## Conseguenze e limiti

Verificare il modello richiesto prima di aprire un lotto. I test con SDK sostituito verificano la costruzione della chiamata. Costi e qualità richiedono misure a parte.

<a id="adr-0047"></a>

## Caricare e validare il catalogo dei prompt VLM all’avvio

Le istruzioni in italiano, le parti dei prompt e i segnaposto sono dati versionati in `prompts/*.json`. Il codice dichiara in `CATALOG` quali parti e variabili usa. Il caricatore verifica che il catalogo sia completo e che ciascun template accetti proprio i parametri previsti dal chiamante.

Un errore come una graffa letterale non raddoppiata potrebbe emergere soltanto al retry di una pagina. Un prompt privo di un’istruzione richiesta potrebbe invece produrre valori plausibili e sbagliati. La validazione precede il primo batch. Tutti i worker leggono la stessa copia in memoria per tutta l’esecuzione. [Contratto del catalogo](../../src/prompt_store.py)

### Scelta della copia

Con `PROMPTS_DIR` esplicito si usa solo quella directory. Un percorso errato interrompe l’avvio del motore VLM, così l’operatore vede che la configurazione richiesta è inutilizzabile. Nella ricerca ordinaria il caricatore prova le posizioni previste e seleziona il primo catalogo interamente valido. `catalog_source()` ne espone la provenienza.

Il catalogo delle **pagine** dell’edge-agent identifica viste e metadati del processo. È un asset distinto: il desktop offline può avviarsi senza importare i prompt VLM. [Test dei template e degli override](../../tests/test_prompt_store.py) · [Confine del desktop offline](0041-edge-agent-solo-offline.md)

<a id="adr-0016"></a>

## Un adapter per famiglia di modelli

- **Interessa:** `extraction/model_adapters.py`, `extraction/llm_factory.py`, `extraction/vlm_client.py`
- **Test:** `tests/test_llm_factory.py`, `tests/test_vlm_call.py`

`extraction/model_adapters.py` contiene un adapter per famiglia. Ogni adapter sa
come costruire il modello LangChain (safety settings, profondità di
ragionamento) e come chiedere e leggere una risposta strutturata:

| Famiglia (prefisso) | Output strutturato | Ragionamento |
|---|---|---|
| `gpt-*`, `o1*`, `o3*`, `o4*` | `with_structured_output` | non gestito |
| `gemini-1.5*` | `json_mode` con schema | non supportato |
| `gemini-3*` | JSON libero + validazione Pydantic | `thinking_level` |
| altri `gemini-*` (2.0, 2.5) | JSON libero + validazione Pydantic | non gestito |

`adapter_for()` è l'unica regola nome → famiglia, con la prima corrispondenza
vincente (le famiglie specifiche prima del genitore). Un nome fuori da ogni
famiglia viene rifiutato, non trattato come OpenAI. `create_chat_model()` tiene
la risoluzione della chiave e verifica che il provider sia quello della famiglia;
`call_vlm()` delega all'adapter e costruisce `_meta` una volta sola.

`LLM_THINKING_LEVEL` vuoto lascia il default del modello; un valore fuori da
`low`/`medium`/`high` blocca la creazione del modello; un livello chiesto a una
famiglia che non lo gestisce produce un `UserWarning` e viene ignorato. Nessun
caso resta silenzioso.

### Alternative valutate

- **Catalogo esplicito modello per modello** (famiglia e prezzo in una tabella
  unica). Più rigido e avrebbe eliminato anche il costo a zero dei modelli senza
  prezzo, ma ogni nuovo modello avrebbe richiesto una modifica al codice. Scelta
  dell'utente: regole per famiglia, così un nuovo `gemini-3.x` funziona senza
  toccare nulla.
- **Correggere solo la condizione su `thinking`.** Chiudeva il sintomo e lasciava
  le altre quattro regole sul nome dove erano.
- **Mappare i livelli su `thinking_budget` per Gemini 2.5 e su `reasoning_effort`
  per OpenAI.** Rimandato: nessun modello del catalogo lo usa e su questa macchina
  non c'è una chiave OpenAI per verificarlo. Oggi quelle famiglie avvisano.

### Conseguenze e verifica

Con `LLM_THINKING_LEVEL=low` il livello arriva ora a `gemini-3.8-flash`. Misura
su 3 run per livello, stesse 9 schermate e stesso ground truth: accuratezza
totale identica (218 su 231 valutazioni con `high` e con `low`, NDG e
denominazioni sempre corretti), token di output -65%, costo per schermata da
circa $0,039 a $0,024, latenza per schermata dimezzata. Con `low` la
`filiale_relazione` troncata passa da 5 a 9 casi su 18 mentre gli errori di sola
spaziatura scendono da 5 a 1: con 3 run la differenza può essere rumore. Il
default spedito nel pacchetto non cambia con questa decisione.

`gemini-2.0-flash-thinking-exp`, che prima riceveva `thinking_level` perché il
nome conteneva `thinking`, ora appartiene alla famiglia Gemini 2.x e avvisa.

`test_thinking_level_reaches_gemini_3_models`, `test_thinking_level_on_a_family_without_it_warns`,
`test_invalid_thinking_level_is_refused` e `test_model_outside_every_family_is_refused`
sono falliti sul codice precedente e passano ora. I sei test di `test_vlm_call.py`
fissano, con l'SDK del provider finto, il comportamento per famiglia che il
refactoring doveva conservare: sono passati prima e dopo, e falliscono se si
altera la strategia di Gemini 1.5, il ruolo del prompt OpenAI o la richiesta di
JSON a Gemini 3.

Gli adapter servono CLI e Tkinter. Il desktop usa il router locale dell'ADR [0041](0041-edge-agent-solo-offline.md).

<a id="adr-0021"></a>

## Caricare dotenv prima del motore nella GUI Tkinter

Tkinter carica dotenv prima degli import del motore. Un import anticipato fissava la configurazione prima della lettura della chiave. La prova in `tests/test_gui_config.py` copre l’ordine di avvio.
