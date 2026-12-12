# 0047 — Caricare e validare il catalogo dei prompt VLM all’avvio

- **Stato:** Accettato
- **Documentato il:** 2026-12-03, dal comportamento già implementato

Le istruzioni in italiano, le parti dei prompt e i segnaposto sono dati versionati in `prompts/*.json`. Il codice dichiara in `CATALOG` quali parti e variabili usa. Il caricatore verifica che il catalogo sia completo e che ciascun template accetti proprio i parametri previsti dal chiamante.

Un errore come una graffa letterale non raddoppiata potrebbe emergere soltanto al retry di una pagina. Un prompt privo di un’istruzione richiesta potrebbe invece produrre valori plausibili e sbagliati. La validazione precede il primo batch. Tutti i worker leggono la stessa copia in memoria per tutta l’esecuzione. [Contratto del catalogo](../../src/prompt_store.py)

## Scelta della copia

Con `PROMPTS_DIR` esplicito si usa solo quella directory. Un percorso errato interrompe l’avvio del motore VLM, così l’operatore vede che la configurazione richiesta è inutilizzabile. Nella ricerca ordinaria il caricatore prova le posizioni previste e seleziona il primo catalogo interamente valido. `catalog_source()` ne espone la provenienza.

Il catalogo delle **pagine** dell’edge-agent identifica viste e metadati del processo. È un asset distinto: il desktop offline può avviarsi senza importare i prompt VLM. [Test dei template e degli override](../../tests/test_prompt_store.py) · [Confine del desktop offline](0041-edge-agent-solo-offline.md)
