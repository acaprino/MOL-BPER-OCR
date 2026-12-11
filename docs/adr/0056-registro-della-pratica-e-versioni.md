# 0056 — Un registro per pratica e versioni numerate degli export e delle acquisizioni

- **Stato:** Accettato
- **Data della decisione:** 2026-12-11
- **Sostituisce:** [0052](0052-verifica-prima-dell-export.md), per l’export delle pratiche numerate. Insieme a [0057](0057-operatore-ed-export-per-pratica.md) sostituisce anche [0055](0055-excel-parziale-riconoscibile.md).
- **Interessa:** `src/edge-agent/practice_ledger.py`, `src/edge-agent/recovery_store.py` (`insert()`, `identity`), `src/edge-agent/local_extraction_client.py`, `src/edge-agent/practice_export.py`, `src/edge-agent/excel_export.py` (`VersionStamp`, foglio «Versioni»), `src/edge-agent/recovery_history.py` (`restore_snapshot()`), `src/edge-agent/ui/practice_dialogs.py`
- **Test:** `tests/test_practice_versioning.py`, `tests/test_workbook_export_coverage.py`, `tests/test_recovery_export.py`
- **Correlati:** [0039](0039-recupero-sessioni.md) · [0033](0033-correzioni-ed-export.md) · [0057](0057-operatore-ed-export-per-pratica.md)

## Contesto

Una pratica PEF viene spesso acquisita in più sessioni. Fino a oggi l’Excel era per sessione: la stessa pratica poteva uscire in più file, ognuno con una parte dei dati. Nessun file diceva quale versione fosse, chi l’avesse prodotta, quali acquisizioni contenesse e cosa fosse cambiato rispetto all’export precedente. Le correzioni dell’operatore sovrascrivevano il valore precedente senza traccia.

## Decisione

Ogni pratica numerata ha un **registro** nell’archivio cifrato di recupero (ADR 0039).

- **Una voce per record.** Ogni voce è il record `ledger/<pratica>/<posizione>`. `RecoveryStore.insert()` lo scrive con `INSERT` semplice: una chiave già presente fa fallire la scrittura (`RecordExistsError`). `put()` e `delete()` rifiutano le chiavi `ledger/`. Il registro non usa mai `REPLACE` o `DELETE`.
- **Catena.** Ogni voce contiene lo SHA-256 della voce precedente. All’apertura l’agent verifica posizioni contigue e catena; una voce mancante o modificata blocca l’apertura dell’archivio (`LedgerError`).
- **Voci.** Acquisizione (`gN`), correzione (valore prima e dopo), vista dichiarata non disponibile (con motivo), sessione esclusa o riammessa, ripristino, export avviato (`vN`), confermato (con lo SHA-256 del file), non riuscito, non registrato. Ogni voce riporta data UTC, operatore dichiarato e utente Windows.
- **Acquisizioni `g1, g2…`.** Una lettura riceve il suo numero alla prima attribuzione alla pratica e lo conserva. Se l’agent si ferma tra il salvataggio del risultato e la voce, il numero viene assegnato al riavvio e la voce è marcata «registrata al riavvio».
- **Versioni `v1, v2…`.** Ogni export avviato consuma un numero. Un numero non si riusa: se la scrittura del file fallisce, la voce «export non riuscito» spiega il buco; se manca la conferma, lo storico mostra la versione con **esito ignoto**.
- **Due fasi.** L’export registra prima «avviato» (numero, ID univoco, tipo, sessioni, acquisizioni, valori esportati, identità dell’archivio `state.identity`), poi scrive il file senza mai sostituirne uno esistente, poi registra «confermato» con lo SHA-256.
- **Ripristino.** `--recovery-restore` lascia nella cartella ripristinata il file `ripristino.json`. Alla prima apertura l’agent scrive una voce «ripristino» in ogni pratica, firmata dall’operatore di quell’avvio, e cancella il file.
- **Export non registrati.** Se l’archivio non scrive, l’operatore può salvare un file marcato NON REGISTRATO. Accanto alla replica resta un promemoria senza valori dei campi (`export-non-registrati/<id>.json`); all’avvio successivo diventa la voce «export non registrato».
- **Foglio «Versioni».** Il file contiene lo storico delle versioni fino a quella corrente e, per ciascuna, solo i campi cambiati rispetto alla versione esportata precedente, con valore prima e dopo. Non elenca le correzioni intermedie. Le proprietà del documento riportano `pef:<pratica>:v<N>` nel titolo, l’ID dell’export nell’identificativo e l’identità dell’archivio nell’oggetto.
- **«Storico versioni».** In **Dati estratti** una finestra in sola lettura mostra tutte le voci del registro della pratica selezionata.

## Alternative valutate

- **Un solo record JSON per pratica, riscritto a ogni voce.** Una scrittura sostituisce tutto lo storico: un errore o una manomissione cancella il passato senza lasciare traccia.
- **Registro in un file di testo in chiaro.** Esporrebbe i valori bancari sulla postazione. Il log `edge-agent.log` riporta operatore, pratica, versioni e nomi dei campi, mai i valori o i motivi.
- **Numerare le versioni contando i file nella cartella.** Una cartella diversa o un file cancellato riporterebbe indietro il numero.

## Conseguenze e verifica

- **Compatibilità.** Le build precedenti rifiutano un archivio che contiene chiavi `ledger/` («Versione dell’archivio delle sessioni non riconosciuta»). Dopo l’aggiornamento non si torna alla build precedente sullo stesso archivio; per farlo serve una copia storica precedente all’aggiornamento.
- **Spazio.** Ogni lettura attribuita aggiunge una voce di poche centinaia di byte. Il registro cresce con l’archivio e segue la sua conservazione.
- **Fuori dal codice.** La conservazione del registro e l’informativa agli operatori sul tracciamento vanno concordate con la banca.

`tests/test_practice_versioning.py` verifica il rifiuto della sostituzione e della cancellazione, la catena interrotta, i numeri `g` stabili dopo il riavvio, il buco spiegato dopo un export non riuscito, lo SHA-256 della conferma, le proprietà del file, la voce di ripristino, l’export non registrato riconciliato al riavvio e il log senza valori.
