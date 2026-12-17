# 0058 — Completezza prima dell’export e chiusura delle letture

**Stato** · Accettata  
**Origine** · 11/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0052, 0055, 0059

## Motivazione e scelta

L’uscita, anche di emergenza, richiede una pratica completa. In Coda una lettura fallita si può escludere con motivo. Una lettura incompleta può essere accettata con motivo e conserva i valori acquisiti. Mappa e anteprima usano la stessa copertura.

## Conseguenze e limiti

Il contrassegno PARZIALE e il foglio di avvertenza della 0055 lasciavano in circolazione file incompleti. Il blocco li sostituisce. Le versioni storiche restano leggibili. Una nuova acquisizione impone di ricontrollare la copertura.

<a id="adr-0058"></a>

## Nessun export parziale: una pratica incompleta resta in lavorazione

- **Interessa:** `src/edge-agent/ui/workbook_export.py`, `src/edge-agent/recovery_export.py`, `src/edge-agent/ui/widgets.py`, `src/edge-agent/local_extraction_client.py` (`export_practice()`, `export_unregistered_copy()`, `export_workbook_with_status()`), `src/edge-agent/practice_versions.py` (`PracticeExportStatus.complete_but_unrecordable`, `practice_file_name()`), `src/edge-agent/excel_export.py`
- **Test:** `tests/test_workbook_export_coverage.py`, `tests/test_practice_export.py`, `tests/test_recovery_export.py`, `tests/test_session_recovery.py`, `tests/test_practice_versions.py`, `tests/test_local_extraction_client.py`, `tests/test_main_window.py`, `tests/test_excel_export.py`

**Pratica PEF.** «Esporta pratica N» scrive una versione solo se la pratica è completa: nessuna lettura in sospeso o da verificare, viste obbligatorie acquisite o dichiarate non disponibili, nessun NDG in conflitto, nessuna modifica non confermata, archivio scrivibile. Altrimenti il dialogo «Pratica non completa» elenca i blocchi e offre solo ciò che li chiude: «Vista non disponibile: …» ed «Escludi Sessione N…», con motivo obbligatorio, poi «Chiudi». Non esiste più «Esporta parziale…». La pratica resta nell’archivio cifrato, anche in un’altra sessione o dopo un riavvio, e si esporta quando è completa.

**Riesportazione.** Una correzione confermata su una pratica completa non aggiunge blocchi: la pratica si riesporta come nuova versione. Una nuova lettura in sospeso, da verificare o con una vista mancante blocca la versione successiva finché non si chiude.

**Excel di sessione delle righe senza numero PEF.** «Esporta Excel» non scrive nulla finché la sessione ha letture in sospeso o da verificare. Il dialogo spiega perché e offre solo «Attendi» o «Torna ai dati». Il nome proposto non porta più `-PARZIALE`. Il riepilogo delle viste mancanti non compare più qui: queste righe non hanno viste obbligatorie per pratica, e le pratiche PEF escono con «Esporta pratica N» ([ADR 0056](0056-export-per-pratica-tra-sessioni.md)).

**Copia non registrata.** Se l’archivio di recupero non scrive, «Salva copia non registrata…» compare solo quando l’archivio è l’unico blocco della pratica. Il file si chiama `pratica-<N>_non-registrata_<data>.xlsx`, senza `-PARZIALE`. Il foglio «Stato export» e le proprietà lo marcano «NON REGISTRATA». Il promemoria e la registrazione al riavvio restano quelli dell’[ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057).

**Esportazione di emergenza.** `--recovery-export` segue la stessa regola.

- Una pratica PEF conclusa riceve la versione successiva `pratica-<N>_v<K>.xlsx`, di tipo `completo`, firmata dall’operatore di `--operatore`. Se l’archivio non scrive, esce la copia non registrata descritta sopra.
- Una pratica non conclusa non produce file. `riepilogo.txt` la elenca come «da riprendere», con i blocchi senza NDG.
- Le righe senza numero PEF di una sessione escono in `sessione-NNN.xlsx` solo se la sessione non ha letture in sospeso o da verificare e nessuna bozza su queste righe. Altrimenti il riepilogo le conta come «da riprendere».
- I dati restano nell’archivio cifrato. Al rilancio dell’agent si completano e si esportano.

**Versioni già scritte.** Il registro è in sola aggiunta. Le versioni `parziale` e `parziale-emergenza` scritte prima di questa decisione si leggono ancora nello Storico versioni e nel foglio «Versioni». Non se ne scrivono di nuove.

### Alternative valutate

- **Export parziale con motivo obbligatorio.** È la scelta dell’ADR 0056, ora superata: un file incompleto della pratica circolerebbe comunque, anche se marcato.
- **Export parziale solo per sessione, non per pratica.** Le righe senza numero PEF sono comunque pratiche consegnate alla banca, e la regola vale per tutte.
- **Copia non registrata anche di una pratica incompleta.** Sarebbe un export parziale che passa dalla porta del guasto all’archivio.
- **Export parziale solo dalla riga di comando, con operatore obbligatorio.** Era la decisione 4 della strategia. È stata scartata: la regola vale ovunque, e la pratica a metà non si perde perché resta nell’archivio cifrato.

### Conseguenze e verifica

- Una lettura da verificare si chiude solo con una nuova cattura riuscita della stessa vista o, se non è attribuita, con «Escludi questa lettura» in Coda. Una lettura incompleta o fallita su una vista che la banca mostra vuota tiene la pratica in lavorazione. Come chiuderla dalla GUI va deciso a parte.
- `export_workbook()` rifiuta sempre l’Excel di sessione con letture aperte (`ExportPendingError`). `export_practice(emergency=True)` non scrive più una versione parziale: permette solo la copia non registrata di una pratica completa.

`tests/test_workbook_export_coverage.py` verifica che il dialogo «Pratica non completa» non offra un export parziale, che non scriva nulla e che la copia non registrata compaia solo per una pratica completa, con il nome senza `-PARZIALE`. `tests/test_practice_export.py` verifica il rifiuto della copia non registrata di una pratica incompleta e la marcatura della copia completa. `tests/test_local_extraction_client.py` verifica il rifiuto dell’Excel di sessione con letture in sospeso. `tests/test_main_window.py` verifica i soli pulsanti «Attendi» e «Torna ai dati». `tests/test_excel_export.py` verifica la marcatura «NON REGISTRATA» della copia completa. `tests/test_practice_export.py` e `tests/test_recovery_export.py` verificano che l’esportazione di emergenza scriva una versione `completo` della pratica conclusa, nessun file per quella da riprendere, la sessione conclusa e il riepilogo «da riprendere». `tests/test_session_recovery.py` verifica il rifiuto su un archivio ripreso.

<a id="adr-0052"></a>

## Verifica prima dell’export Excel

La Coda deve conservare tutti gli esiti con verifica aperta anche oltre cento risultati recenti. L’esclusione per sessione e progressivo conserva motivo, ora ed esito originale. L’anteprima controlla ogni pratica con le regole della Mappa.

<a id="adr-0055"></a>

## Un Excel parziale lo dichiara al proprio interno

Il vecchio suffisso `-PARZIALE` e il foglio «Stato export» identificano file storici. Restano esclusi dal flusso di produzione corrente.

<a id="adr-0059"></a>

## Una lettura da verificare si chiude in Coda con un motivo

- **Completa:** [0058](0058-nessun-export-parziale.md) (la conseguenza lasciata aperta: come chiudere dalla GUI una lettura fallita o incompleta)
- **Interessa:** `src/edge-agent/local_extraction_client.py` (`exclude_reading()`, `accept_reading()`), `src/edge-agent/work_queue.py` (`EXCLUDABLE_STATES`, stato `accepted`), `src/edge-agent/ui/queue_tab.py`, `src/edge-agent/capture_navigation.py` (`counts_as_view_capture()`), `src/edge-agent/practice_versions.py` (`ReadingExclusion.accepted`, esito `inclusa, accettata incompleta`)
- **Test:** `tests/test_practice_export.py`, `tests/test_queue_review.py`, `tests/test_practice_versions.py`

**Lettura fallita o scaduta.** In Coda compare «Escludi questa lettura», con motivo obbligatorio. La lettura non ha dati: smette di bloccare la pratica. Il suo risultato d’errore si salva insieme all’esclusione, al posto dei pixel conservati per il nuovo tentativo, così un riavvio non la rilegge.

**Lettura incompleta.** In Coda compare «Accetta così», con motivo obbligatorio, per esempio che in banca il campo è vuoto. I campi letti valgono per la pratica e la vista conta come acquisita. I campi vuoti si correggono a mano in Dati estratti, come ogni correzione. Una lettura incompleta non si esclude: perderebbe i campi letti bene.

**Firma.** Esclusione e accettazione registrano motivo, ora e operatore nell’archivio cifrato. Lo Storico versioni le mostra in «Decisioni ed esclusioni» per ogni pratica che la lettura bloccava: la pratica a cui appartiene oppure, se la pratica non è nota, quelle della sua sessione. In «Acquisizioni» una lettura accettata ha esito «inclusa, accettata incompleta». Il registro tecnico non riporta il motivo.

Una lettura chiusa così non torna da verificare, neanche dopo un riavvio. Una nuova cattura riuscita della stessa vista resta l’alternativa preferibile, e la Coda la suggerisce per prima.

### Alternative valutate

- **Due chiusure per campo** («valore inserito a mano» o «campo assente in banca», per ogni campo obbligatorio mancante). Più precisa, ma aggiunge un modello di decisione per campo accanto alle correzioni, che già registrano il valore inserito a mano con operatore e data.
- **Nessuna chiusura.** Una pratica con un campo vuoto in banca non si esporterebbe mai.
- **Esclusione anche della lettura incompleta.** Toglierebbe dalla pratica anche i campi letti bene.

### Conseguenze e verifica

- Un archivio con accettazioni (`review_acceptance/…`) non si apre con una build precedente, come già un archivio con il registro dell’[ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057).
- La Guida alla pratica nella scheda Cattura segue le letture man mano che arrivano: una vista accettata dopo risulta acquisita nello stato dell’export, non subito nella guida della cattura in corso.

`tests/test_practice_export.py` verifica che una lettura fallita o scaduta esclusa con un motivo sblocchi l’export, che dopo un riavvio resti esclusa e non venga riletta, e che l’esclusione compaia firmata nello storico. Verifica anche che una lettura incompleta non si escluda, che accettata con un motivo sblocchi l’export, conservi i campi letti e lasci correggere a mano quello vuoto, resti accettata dopo un riavvio e compaia firmata nello storico, e che senza motivo nulla cambi. `tests/test_queue_review.py` verifica che la Coda offra solo «Escludi questa lettura» per una lettura fallita e solo «Accetta così» per una incompleta, e che il motivo inserito chiuda la lettura. `tests/test_practice_versions.py` verifica l’esito «inclusa, accettata incompleta».
