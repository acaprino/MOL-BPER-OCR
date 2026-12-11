# 0052 — Verifica prima dell’export Excel

- **Stato:** Sostituito da [0056](0056-registro-della-pratica-e-versioni.md) e [0057](0057-operatore-ed-export-per-pratica.md) per le pratiche numerate. Resta valido per la Coda e l’esclusione di una lettura.

## Contesto

Una lettura senza pratica verificabile poteva continuare a bloccare l’export dopo una cattura corretta. Dopo cento esiti recenti spariva anche dalla Coda. Una sessione senza blocchi poteva invece esportare mentre Mappa indicava ancora viste obbligatorie da acquisire.

## Decisione

La Coda conserva tutti gli esiti che richiedono verifica e offre un filtro per mostrarli insieme. Per una lettura definitivamente priva di attribuzione o in conflitto, l’operatore può escludere lo scatto indicando un motivo. La decisione riguarda la coppia sessione e progressivo. Il registro conserva l’esito originale e registra l’esclusione con motivo e ora. Al riavvio l’esclusione continua a impedire che i valori dello scatto entrino nel fascicolo.

Prima del salvataggio, l’anteprima Excel usa lo stesso catalogo e la stessa ricostruzione di Mappa per mostrare la copertura obbligatoria di ogni pratica identificata. Le viste mancanti sono indicate nel dialogo e l’operatore può proseguire. Le letture in corso o da verificare seguono la conferma di export parziale.

## Verifica

- [Scenari Gherkin](../../tests/features/practice_capture_review.feature) per visibilità, esclusione, riavvio ed export.
- [Anteprima Excel](../../tests/test_workbook_export_coverage.py) con due pratiche sullo stesso NDG.
