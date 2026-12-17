# 0004 — Estrazione VLM da file, ritagli e riletture selettive

**Accettata il 2026-08-17 · Aggiornata il 2026-12-17**  
Integra 0010, 0018 e 0019 accettate. Implementata in `src/extraction/pipeline.py` per CLI e Tkinter con gli [adapter](0016-adapter-per-famiglia-di-modelli.md).

## Problema e ingresso

Ogni pagina mostra un sottoinsieme dei campi. Una tabella vuota può essere corretta. Rileggere bande contenenti il Navigatore può produrre soggetti inventati. Ritagliare per sola proporzione può troncare il cliente perché i pannelli usano pixel CSS.

I file sono candidati a `CONTENT_CROP` solo entro il 5% di 848/679 e con lato lungo fra 800 e 900 px. In memoria occorre abilitare `allow_content_crop`. Quando calibrato, il main riceve il contenuto e l’anchor la fascia alta. Altrimenti entrambi ricevono il frame intero dopo il limite dimensionale. `_content_crop` e i ritagli di debug esplicitano la scelta. Una geometria compatibile non prova l’origine del file.

## Decisione e precedenze

1. **Anchor.** NDG e denominazione sotto `ANCHOR_CONF_MIN` (0,95) sono annullati prima del suggerimento al main. Gli anchor ammessi prevalgono. Per `_practice_number` servono stessa soglia e sole cifre ASCII. Con `STOP_ON_ANCHOR_UNCERTAIN` attivo e i due anchor nulli ci si ferma.
2. **Main e retry.** Leggere campi, tabelle e cinque tooltip transitori. Normalizzare `tipo`. Rileggere HEADER, BODY e FOOTER in ordine per valori mancanti o sotto `RETRY_CONF_MIN` (0,60). Il default `MAX_CALLS_PER_SCREEN = 2 + len(AREA_TO_FIELDS)` permette cinque passate logiche. Con quattro la nota in fondo può perdere il retry. Tentativi di rete, token, costo stimato e latenza restano distinti dal budget.
3. **Tabelle.** Fuori taratura un retry può solo riempire una tabella vuota. In taratura prevale una tabella più lunga o, a pari lunghezza, con confidenza media maggiore. Per inizializzare Soggetti vuota ammettere singolarmente righe con confidenza almeno pari alla soglia e NDG o denominazione presenti. Il solo ruolo non identifica una persona.
4. **Pubblicazione.** Applicare coerenza dei tooltip preservando un `tipo` recuperato anche con tooltip BMB. Per i primi quattro soggetti NDG, denominazione e ruolo competono con gli scalari tramite `pick_best`. Prevalgono valore presente, confidenza maggiore, poi scalare esistente. `table_sources` è locale alla singola estrazione. Solo se vince la cella `_field_sources` prende `CONTENT_MAIN` o `RETRY_BODY` della tabella accettata. Generare voci canoniche e stato dall’identità finale.

## Limiti

Fuori geometria un retry scalare può ancora leggere la zona sbagliata. Una riga plausibile ma errata può superare il filtro. Le immagini affidate al provider seguono un confine diverso dal [desktop offline](0041-edge-agent-solo-offline.md).

[Ritagli](../../tests/test_content_crop.py) · [Budget](../../tests/test_pipeline_retry.py) · [Soggetti](../../tests/test_pipeline_retry_subjects.py) · [Postprocessing](../../tests/test_pipeline_postprocessing.py) · [Flussi](../05-workflows.md)
