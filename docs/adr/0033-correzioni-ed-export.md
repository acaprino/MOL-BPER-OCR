# 0033 — Applicare le correzioni dell’operatore alle righe esportate

- **Stato:** Accettato
- **Data della decisione:** 2026-11-22

## Decisione

Una correzione appartiene alla pratica. Se l'operatore rettifica un importo mentre sono in coda altri scatti, la fusione automatica continua con `pick_best()` e il valore confermato dall'operatore prevale nel risultato pubblicato. Il valore estratto resta disponibile per il confronto e il ripristino. La chiave è `pef:<numero pratica>` per i fascicoli identificati dal contesto e l'NDG normalizzato per le sessioni storiche. L'NDG e le righe prive di NDG sono esclusi dalla modifica.

Le due schede usano `export_workbook()` e le stesse righe della tabella. Excel riceve i testi come stringhe, comprese le formule digitate come testo. Le correzioni confermate e le bozze sopravvivono al riavvio tramite l'archivio cifrato ([0039](0039-recupero-sessioni.md)).

## Verifica

[Consolidamento](../../tests/test_practice_consolidation.py) · [Modifica e ripristino in tabella](../../tests/test_data_table_tab.py) · [Export del client](../../tests/test_local_extraction_client.py)
