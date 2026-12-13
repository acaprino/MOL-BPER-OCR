# 0058 — Nessun export parziale: una pratica incompleta resta in lavorazione

- **Stato:** Accettato
- **Data della decisione:** 2026-12-11
- **Sostituisce in parte:** [0052](0052-verifica-prima-dell-export.md) («Esporta parziale» con letture in sospeso o da verificare, «Continua al salvataggio» con viste mancanti), [0055](0055-excel-parziale-riconoscibile.md) (nome `-PARZIALE` e foglio «Stato export» proposti dalla GUI), [0056](0056-export-per-pratica-tra-sessioni.md) («Esporta parziale…» con motivo) e [0057](0057-versioni-export-acquisizioni-operatore.md) (versioni `parziale` dalla GUI e `parziale-emergenza` da `--recovery-export`; copia non registrata di una pratica incompleta)
- **Interessa:** `src/edge-agent/ui/workbook_export.py`, `src/edge-agent/recovery_export.py`, `src/edge-agent/ui/widgets.py`, `src/edge-agent/local_extraction_client.py` (`export_practice()`, `export_unregistered_copy()`, `export_workbook_with_status()`), `src/edge-agent/practice_versions.py` (`PracticeExportStatus.complete_but_unrecordable`, `practice_file_name()`), `src/edge-agent/excel_export.py`
- **Test:** `tests/test_workbook_export_coverage.py`, `tests/test_practice_export.py`, `tests/test_recovery_export.py`, `tests/test_session_recovery.py`, `tests/test_practice_versions.py`, `tests/test_local_extraction_client.py`, `tests/test_main_window.py`, `tests/test_excel_export.py`
- **Correlati:** [0039](0039-recupero-sessioni.md) · [0056](0056-export-per-pratica-tra-sessioni.md) · [0057](0057-versioni-export-acquisizioni-operatore.md)

## Contesto

Le ADR 0052, 0055, 0056 e 0057 lasciavano uscire un Excel incompleto: dalla GUI per sessione con «Esporta parziale», per pratica con «Esporta parziale…» e un motivo; dalla riga di comando con una versione `parziale-emergenza` per ogni pratica. Il file era marcato, ma restava un Excel della pratica in circolazione prima che il lavoro fosse finito. Il responsabile del progetto ha stabilito che una pratica si esporta solo a processo concluso, anche nell’esportazione di emergenza. Una pratica a metà resta un lavoro in corso, da riprendere e continuare. Una pratica conclusa si può aggiornare e riesportare, anche dopo una correzione a mano.

## Decisione

**Pratica PEF.** «Esporta pratica N» scrive una versione solo se la pratica è completa: nessuna lettura in sospeso o da verificare, viste obbligatorie acquisite o dichiarate non disponibili, nessun NDG in conflitto, nessuna modifica non confermata, archivio scrivibile. Altrimenti il dialogo «Pratica non completa» elenca i blocchi e offre solo ciò che li chiude: «Vista non disponibile: …» ed «Escludi Sessione N…», con motivo obbligatorio, poi «Chiudi». Non esiste più «Esporta parziale…». La pratica resta nell’archivio cifrato, anche in un’altra sessione o dopo un riavvio, e si esporta quando è completa.

**Riesportazione.** Una correzione confermata su una pratica completa non aggiunge blocchi: la pratica si riesporta come nuova versione. Una nuova lettura in sospeso, da verificare o con una vista mancante blocca la versione successiva finché non si chiude.

**Excel di sessione delle righe senza numero PEF.** «Esporta Excel» non scrive nulla finché la sessione ha letture in sospeso o da verificare. Il dialogo spiega perché e offre solo «Attendi» o «Torna ai dati». Il nome proposto non porta più `-PARZIALE`. Il riepilogo delle viste mancanti non compare più qui: queste righe non hanno viste obbligatorie per pratica, e le pratiche PEF escono con «Esporta pratica N» ([ADR 0056](0056-export-per-pratica-tra-sessioni.md)).

**Copia non registrata.** Se l’archivio di recupero non scrive, «Salva copia non registrata…» compare solo quando l’archivio è l’unico blocco della pratica. Il file si chiama `pratica-<N>_non-registrata_<data>.xlsx`, senza `-PARZIALE`. Il foglio «Stato export» e le proprietà lo marcano «NON REGISTRATA». Il promemoria e la registrazione al riavvio restano quelli dell’[ADR 0057](0057-versioni-export-acquisizioni-operatore.md).

**Esportazione di emergenza.** `--recovery-export` segue la stessa regola.

- Una pratica PEF conclusa riceve la versione successiva `pratica-<N>_v<K>.xlsx`, di tipo `completo`, firmata dall’operatore di `--operatore`. Se l’archivio non scrive, esce la copia non registrata descritta sopra.
- Una pratica non conclusa non produce file. `riepilogo.txt` la elenca come «da riprendere», con i blocchi senza NDG.
- Le righe senza numero PEF di una sessione escono in `sessione-NNN.xlsx` solo se la sessione non ha letture in sospeso o da verificare e nessuna bozza su queste righe. Altrimenti il riepilogo le conta come «da riprendere».
- I dati restano nell’archivio cifrato. Al rilancio dell’agent si completano e si esportano.

**Versioni già scritte.** Il registro è in sola aggiunta. Le versioni `parziale` e `parziale-emergenza` scritte prima di questa decisione si leggono ancora nello Storico versioni e nel foglio «Versioni». Non se ne scrivono di nuove.

## Alternative valutate

- **Export parziale con motivo obbligatorio.** È la scelta dell’ADR 0056, ora superata: un file incompleto della pratica circolerebbe comunque, anche se marcato.
- **Export parziale solo per sessione, non per pratica.** Le righe senza numero PEF sono comunque pratiche consegnate alla banca, e la regola vale per tutte.
- **Copia non registrata anche di una pratica incompleta.** Sarebbe un export parziale che passa dalla porta del guasto all’archivio.
- **Export parziale solo dalla riga di comando, con operatore obbligatorio.** Era la decisione 4 della strategia. È stata scartata: la regola vale ovunque, e la pratica a metà non si perde perché resta nell’archivio cifrato.

## Conseguenze e verifica

- Una lettura da verificare si chiude solo con una nuova cattura riuscita della stessa vista o, se non è attribuita, con «Escludi questa lettura» in Coda. Una lettura incompleta o fallita su una vista che la banca mostra vuota tiene la pratica in lavorazione. Come chiuderla dalla GUI va deciso a parte.
- `export_workbook()` rifiuta sempre l’Excel di sessione con letture aperte (`ExportPendingError`). `export_practice(emergency=True)` non scrive più una versione parziale: permette solo la copia non registrata di una pratica completa.

`tests/test_workbook_export_coverage.py` verifica che il dialogo «Pratica non completa» non offra un export parziale, che non scriva nulla e che la copia non registrata compaia solo per una pratica completa, con il nome senza `-PARZIALE`. `tests/test_practice_export.py` verifica il rifiuto della copia non registrata di una pratica incompleta e la marcatura della copia completa. `tests/test_local_extraction_client.py` verifica il rifiuto dell’Excel di sessione con letture in sospeso. `tests/test_main_window.py` verifica i soli pulsanti «Attendi» e «Torna ai dati». `tests/test_excel_export.py` verifica la marcatura «NON REGISTRATA» della copia completa. `tests/test_practice_export.py` e `tests/test_recovery_export.py` verificano che l’esportazione di emergenza scriva una versione `completo` della pratica conclusa, nessun file per quella da riprendere, la sessione conclusa e il riepilogo «da riprendere». `tests/test_session_recovery.py` verifica il rifiuto su un archivio ripreso.
