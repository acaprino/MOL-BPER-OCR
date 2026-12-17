# 0054 — Identificativi, quantità ed esiti misurabili

**Accettata il 2026-12-11 · Aggiornata il 2026-12-17**  
Integra 0017 accettata e sostituisce il suo trattamento numerico di `n_fido`. Implementata in `src/extraction/normalization.py` ed `evaluation.py`.

## Problema e decisione

Trattare ogni sequenza di cifre come importo rende F1 e G1 indistinguibili. La somiglianza testuale può accettare un rapporto lungo con una cifra errata. L’identità deve essere coerente fra valutazione, replay e [consolidamento](0056-export-per-pratica-tra-sessioni.md).

| Campo | Regola |
|---|---|
| `ndg` e `ndg_1`…`ndg_4` | `normalize_ndg` conserva lettere ASCII maiuscole e cifre. Rimuove zeri iniziali solo per codici interamente numerici. Mancante → `None`. Uguaglianza esatta, quindi 12.345 equivale a 12345 e 0012345/A resta distinto da 12345/B. |
| `n_fido` e `rapporto` | `classify_field` riusa `normalize_value` del training. NFKC, confronto senza spazi o distinzione di maiuscole, preservando lettere e zeri. |
| `importo_euro` | Solo questa chiave esatta usa la normalizzazione delle quantità. |

`dataset_mismatch_guard` confronta l’identità di testata, può usare i soggetti in assenza di NDG e confronta la denominazione con `norm_text`. Un identificativo assente da solo non prova un’incompatibilità.

## Denominatore e limiti

`load_dataset_truth` nella CLI e in Tkinter riusa `SCORED_OUTCOMES` per `valori.csv` dell’[archivio](0027-ogni-pratica-ha-un-ruolo.md). Sono misurabili TRASCRITTO, VUOTO e NON VISIBILE, inclusi i casi in cui un valore inventato va rilevato. PARZIALE, DERIVATO e NON LEGGIBILE non attestano il valore completo visibile. `GroundTruth.unscored` ne mantiene motivo e conteggio `not_measurable`. Restano fuori da RAW, FILTERED, guardia, dettaglio e debug.

Il vecchio workbook e `dati.csv` senza esiti valutano tutte le righe. La pratica di riferimento 51350695 mantiene il denominatore. Altrove le percentuali precedenti richiedono ricalcolo. Il replay `bper-emulator/live_test.py` condivide il confronto dei codici. La misura delle parole OCR rimane distinta dalla correttezza del campo.

[Archivio](../../data/README.md) · [Normalizzazione](../../tests/test_normalization.py) · [Esiti](../../tests/test_evaluation_outcomes.py) · [Replay](../../tests/test_bper_live_harness.py)
