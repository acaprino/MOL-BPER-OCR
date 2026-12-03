# 0004 — Leggere prima l’identità, poi il contenuto e infine le aree deboli

- **Stato:** Accettato
- **Data della decisione:** 2026-08-17

CLI e Tkinter condividono la stessa pipeline VLM per screenshot. Una pagina può contenere una sola nota e nessuna tabella: l’assenza di molti campi è quindi normale. Il motore conserva le letture affidabili e concentra i passaggi successivi sulle aree deboli.

## Ordine delle decisioni

1. **Anchor.** Leggere NDG e denominazione. Un valore sotto `ANCHOR_CONF_MIN` (default 0,95) viene annullato prima di costruire il suggerimento per il main. Un anchor accettato prevale sulla lettura main dello stesso identificatore. Con `STOP_ON_ANCHOR_UNCERTAIN` attivo e entrambi gli anchor nulli, il motore termina dopo questa passata.
2. **Main e retry.** Leggere campi e tabelle, applicare gli anchor e normalizzare `tipo`. Rileggere HEADER, BODY e FOOTER nell’ordine dichiarato quando esistono campi assenti o sotto `RETRY_CONF_MIN`. I cinque tooltip transitori sono letti nel main. [Geometria dei ritagli](0010-ritaglio-autorizzato-dal-percorso-e-dalla-famiglia.md) · [Ammissione delle righe](0019-filtro-soggetti-da-retry-su-tabella-vuota.md)
3. **Coerenza e pubblicazione.** Applicare le regole sui tooltip dopo i retry. Se un retry ha recuperato `tipo`, quel valore sopravvive anche in presenza del tooltip BMB. Appiattire i primi quattro soggetti, produrre le voci canoniche e calcolare lo stato sull’identità finale. [Merge e provenienza dei soggetti](0018-appiattimento-soggetti-con-merge-e-provenienza.md)

## Perché il budget dipende dalle aree

Il default è `2 + len(AREA_TO_FIELDS)`, oggi cinque passate logiche. Con quattro, su «Note da Richiesta» header e corpo possono consumare entrambi i retry perché hanno campi assenti. Proprio la nota in fondo resta senza rilettura. Un override più basso sacrifica le ultime aree deboli.

Ogni risposta alimenta il riepilogo di token, costo stimato e latenza. Gli errori transitori del provider possono provocare tentativi di rete all’interno di una passata. Il budget limita le aree rilette e non determina una spesa massima. [Sequenza nel motore](../../src/extraction/pipeline.py) · [Test del budget](../../tests/test_pipeline_retry.py) · [Test di precedenza e coerenza](../../tests/test_pipeline_postprocessing.py)
