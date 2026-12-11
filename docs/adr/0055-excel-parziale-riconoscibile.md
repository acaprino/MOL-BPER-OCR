# 0055 — Un Excel parziale lo dichiara al proprio interno

- **Stato:** Sostituito da [0057](0057-operatore-ed-export-per-pratica.md). Il foglio **Stato export** resta, ma l’export parziale di una pratica numerata richiede un motivo ed è una versione numerata; l’Excel per sessione vale solo per le righe senza numero pratica.
- **Data della decisione:** 2026-12-11
- **Interessa:** `src/edge-agent/excel_export.py`, `src/edge-agent/local_extraction_client.py`, `src/edge-agent/ui/workbook_export.py`, `src/edge-agent/ui/widgets.py`, `src/edge-agent/recovery_export.py`
- **Test:** `tests/test_local_extraction_client.py`, `tests/test_workbook_export_coverage.py`, `tests/test_recovery_export.py`
- **Correlati:** [0033](0033-correzioni-ed-export.md) · [0039](0039-recupero-sessioni.md) · [0052](0052-verifica-prima-dell-export.md)

## Contesto

L’[ADR 0052](0052-verifica-prima-dell-export.md) avvisa l’operatore prima di un export con letture in sospeso, letture da verificare o viste obbligatorie mancanti, e gli lascia la scelta di proseguire. L’avviso restava però nell’app. Il file salvato dalla GUI aveva lo stesso nome proposto e la stessa forma di un export completo. Chi lo riceveva non poteva sapere che era parziale. L’esportazione di emergenza segnava `-PARZIALE` solo per letture e bozze, e scriveva `COMPLETA` per una pratica numerata senza tutte le viste obbligatorie.

## Decisione

Un Excel è parziale quando, al momento dell’istantanea esportata, ha letture in sospeso, letture da verificare o pratiche numerate con viste obbligatorie da acquisire. La copertura è quella dell’anteprima e di Mappa.

- Il file parziale contiene il secondo foglio **Stato export**, con la linguetta rossa. Riporta `Excel PARZIALE`, il numero di letture in sospeso e da verificare e, per numero pratica, le viste obbligatorie da acquisire. Le proprietà del documento hanno la parola chiave `PARZIALE`.
- Il foglio **Dati Estratti** resta il primo e il foglio attivo, con la doppia intestazione invariata. Un export completo contiene solo quel foglio.
- La GUI propone `pratiche_<data>-PARZIALE.xlsx` quando l’anteprima trova letture o viste mancanti. L’operatore può cambiare il nome, ma il foglio resta nel file.
- L’esportazione di emergenza considera parziale anche una sessione con viste obbligatorie mancanti e le elenca per pratica nel riepilogo.
- La marcatura `partial:` che tiene la sessione «da aggiornare» continua a dipendere solo dalle letture, come nell’ADR 0052. Una vista mancante resta una scelta dell’operatore e non rende l’export obsoleto.

## Alternative valutate

- **Solo il nome del file.** Si perde con una rinomina o una copia del contenuto.
- **Una riga di avviso sopra l’intestazione.** Sposta le righe di dati e rompe il contratto delle due righe di intestazione letto da chi importa il file.
- **Un foglio di stato anche negli export completi.** Un foglio in più in ogni file non aggiunge informazione: la sua assenza indica già un export completo.

## Conseguenze e verifica

Il foglio descrive l’istantanea scritta. Un dato arrivato dopo l’export richiede un nuovo export, come prima. Una bozza di cella non confermata rende parziale solo il nome del file di emergenza, perché non entra nell’Excel.

`tests/test_local_extraction_client.py` verifica il foglio e la parola chiave di un export con una lettura in sospeso e il solo foglio dati di un export completo. `tests/test_workbook_export_coverage.py` verifica il nome proposto e le viste mancanti nel foglio dopo l’anteprima della GUI. `tests/test_recovery_export.py` verifica nome e riepilogo dell’esportazione di emergenza per una pratica con viste mancanti.
