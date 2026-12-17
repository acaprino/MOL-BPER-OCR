# 0060 — Versioni, responsabilità dell’operatore e integrità del registro

**Stato** · Accettata  
**Origine** · 12/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0057

## Motivazione e scelta

Ogni versione conserva l’autore e le decisioni valide al momento della produzione. Una modifica successiva apre una nuova versione. Le azioni firmate richiedono l’operatore identificato.

## Conseguenze e limiti

Il vincolo vale anche dopo la ripresa. La disponibilità di una vecchia versione completa non autorizza la pubblicazione di un aggiornamento incompleto.

<a id="adr-0060"></a>

## Senza operatore non si firma, e ogni versione sigilla le decisioni che l’hanno resa completa

- **Completa:** [0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057) (operatore non indicato dopo un rilancio; foglio «Versioni»; decisioni fuori dal registro) e [0059](0058-nessun-export-parziale.md#adr-0059) (letture chiuse in Coda dichiarate nell’Excel)
- **Interessa:** `src/edge-agent/local_extraction_client.py` (`OperatorRequired`, `operator_missing`, `export_practice()`), `src/edge-agent/ui/main_window.py`, `src/edge-agent/ui/shell.py`, `src/edge-agent/practice_versions.py` (`ExportEvent.decisions`, `plan_export()`, `version_sheet()`)
- **Test:** `tests/test_practice_export.py`, `tests/test_operator_window.py`, `tests/test_practice_versions.py`

**Senza operatore non si firma.** Un client a cui è stato dato un nome rifiuta, finché il nome manca, ogni azione che l’operatore firma: correzione e ripristino di un valore, decisione su una vista, esclusione o accettazione di una lettura, esclusione o riammissione di una sessione, export della pratica, copia non registrata ed Excel di sessione. L’errore è `OperatorRequired`. Nella finestra, finché l’operatore manca:

- l’intestazione mostra «Operatore: non indicato» e un avviso spiega come proseguire;
- le pagine (Cattura, Dati estratti, Coda, Mappa) sono disattivate;
- «Cambia operatore» e l’avvio della cattura chiedono il nome e sbloccano le pagine;
- l’export dall’area di notifica chiede prima il nome.

Un client costruito senza operatore, come nell’uso da libreria e negli archivi precedenti, continua a firmare «non registrato»: la finestra e l’esportazione di emergenza danno sempre un nome.

**Ogni versione sigilla le proprie decisioni.** La voce che riserva una versione contiene le decisioni sulle viste e sulle letture registrate fino a quel momento: ambito, data, sessione, oggetto, decisione, motivo e operatore. La voce è nel registro in sola aggiunta e nella catena di hash ([ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057)): una decisione cambiata dopo non altera ciò che la versione dichiara. Le esclusioni di sessione sono già voci del registro.

**Il foglio «Versioni» le dichiara.** Accanto a «Decisioni sulle viste» il foglio ha la sezione «Decisioni sulle letture»: letture incomplete accettate e letture escluse, con motivo e operatore. Le due sezioni leggono le decisioni sigillate nella versione del file. Una versione riservata prima di questa decisione non le ha sigillate: per quella il foglio legge lo storico fino alla data della versione, come prima.

### Alternative valutate

- **Firmare «non registrato» e segnalarlo nello storico.** Lascia nel registro voci senza autore proprio quando alla postazione c’è una persona diversa.
- **Chiudere l’app se al rilancio non arriva un nome.** Fermerebbe anche le letture già in coda e toglierebbe la finestra a chi stava lavorando.
- **Spostare le decisioni di sessione nel registro della pratica.** Più completo, ma cambia il formato di tre record e il loro recupero. Sigillarle nella versione protegge il punto che conta: ciò che un file consegnato dichiara.
- **Riportare le letture chiuse solo nello Storico versioni.** Lo storico resta sulla postazione; il file viaggia.

### Conseguenze e verifica

- **Compatibilità.** Una voce di versione con le decisioni sigillate non si apre con le build precedenti a questa, come già per ogni nuovo contenuto del registro ([ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057)). Le voci scritte prima si leggono ancora.
- **Limiti noti, non corretti qui.** Dopo `--recovery-restore` l’archivio ripristinato conserva la stessa identità e può riemettere un numero di versione già usato: le due versioni si distinguono per ID dell’export e SHA-256 del file. La catena rileva una voce modificata, tolta o spostata, non la rimozione delle ultime voci.
- Le decisioni di sessione restano riscrivibili fino al primo export che le sigilla.

`tests/test_practice_export.py` verifica che un operatore ritirato non corregga, non decida, non escluda, non accetti e non esporti, che un nuovo nome torni a firmare, che la versione sigilli la lettura accettata e la vista dichiarata, che il sigillo resti dopo un riavvio, che una decisione successiva non entri in una versione precedente e che il file dichiari la lettura accettata e quella esclusa. `tests/test_operator_window.py` verifica pagine disattivate, intestazione, sblocco con il nome ed export dall’area di notifica. `tests/test_practice_versions.py` verifica il sigillo nella voce, il ricaricamento, il rifiuto di un ambito sconosciuto, le voci precedenti al sigillo e le due sezioni del foglio.

<a id="adr-0057"></a>

## Versioni di export e di acquisizione, con l’operatore registrato

Per le versioni storiche valgono i formati descritti qui. L’ammissibilità attuale segue la 0058.

- **Interessa:** `src/edge-agent/practice_versions.py`, `src/edge-agent/recovery_store.py` (`commit()`, `identity`), `src/edge-agent/recovery_history.py` (`restore_snapshot()`), `src/edge-agent/local_extraction_client.py`, `src/edge-agent/excel_export.py`, `src/edge-agent/operator_identity.py`, `src/edge-agent/operator_dialog.py`, `src/edge-agent/edge_agent.py`, `src/edge-agent/ui/main_window.py`, `src/edge-agent/ui/shell.py`, `src/edge-agent/ui/version_history.py`, `src/edge-agent/recovery_export.py`
- **Test:** `tests/test_practice_versions.py`, `tests/test_grab_versions.py`, `tests/test_practice_export.py`, `tests/test_recovery_store.py`, `tests/test_operator_identity.py`, `tests/test_operator_dialog.py`, `tests/test_operator_window.py`, `tests/test_edge_agent_startup.py`, `tests/test_excel_export.py`, `tests/test_recovery_export.py`

**Registro per pratica.** Ogni pratica numerata ha un registro nell’archivio cifrato di recupero ([ADR 0039](0039-recupero-sessioni.md)), una voce per chiave `practice/<N>/<indice>`.

- `RecoveryStore.commit()` inserisce una voce con un `INSERT` semplice: una chiave già presente fa fallire l’intera scrittura, e una voce non si cancella. Il registro non usa mai `REPLACE` o `DELETE`.
- Ogni voce contiene lo SHA-256 della voce precedente. All’apertura l’agent verifica indici contigui e catena: una voce modificata, tolta o spostata blocca l’apertura dell’archivio. Le voci scritte prima della catena si leggono ancora; dopo la prima voce con la catena, ogni voce deve continuarla.
- Voci: acquisizione `gN`, correzione (valore prima e dopo, o ripristino), sessione esclusa o riammessa (con motivo), versione riservata `vN`, esito della versione, ripristino dell’archivio, copia non registrata. Ogni voce ha data UTC e operatore. Le decisioni sulle viste restano nel record di navigazione della sessione, con ora, operatore e motivo.

**Acquisizioni `g1, g2…`.** Una lettura riceve il numero quando è attribuita alla pratica e lo conserva, anche dopo un riavvio o un’esclusione. Al primo avvio su un archivio precedente l’agent fa una copia storica, poi numera le letture esistenti, marcate come storiche.

**Versioni `v1, v2…`.**

- L’export riserva la versione in una sola scrittura con le acquisizioni ancora da numerare. La voce porta tipo, file, sessioni, acquisizioni, valori esportati, impronta della riga, un ID univoco dell’export e l’identità dell’archivio (`state.identity`).
- Poi scrive il file senza sostituirne uno esistente e registra l’esito: «scritta» con lo SHA-256 del file, o «non riuscita» con la classe dell’errore.
- Un numero non si riusa. Un esito mai registrato, per esempio dopo un arresto, compare come «esito non registrato».
- Una versione con la stessa impronta di una già scritta è «identica alla vM».
- Tipi: `completo`, `parziale` (dalla GUI, con motivo, [ADR 0056](0056-export-per-pratica-tra-sessioni.md)) e `parziale-emergenza` (dalla riga di comando).

**Il file.**

- Il foglio «Versioni» elenca le versioni fino a quella del file, i campi cambiati rispetto alla versione precedente con valore prima e dopo, le acquisizioni incluse, le viste dichiarate non disponibili e le sessioni. Non elenca le correzioni intermedie.
- Le proprietà del documento portano `pef:<N>:v<K>` come identificativo, l’operatore come ultimo autore e `export <ID> · archivio <identità>` come categoria.
- Nomi, motivi e valori sono scritti come testo (`data_type = "s"`).

**Copia non registrata.** Se l’archivio non scrive, l’operatore può salvare `pratica-<N>_non-registrata_<data>-PARZIALE.xlsx`, marcato PARZIALE / NON REGISTRATA. Nella cartella di recupero resta un promemoria senza valori dei campi (`export-non-registrati/<id>.json`: pratica, file, data, SHA-256, operatore). All’avvio successivo diventa una voce del registro e il promemoria viene rimosso.

**Ripristino.** `--recovery-restore` lascia `ripristino.json` nella cartella ripristinata. Al primo avvio su quella cartella l’agent scrive una voce «ripristino» in ogni pratica, firmata dall’operatore di quell’avvio, e rimuove il file.

**Operatore.**

- Al lancio, anche con `--tray --autostart` e con l’avvio automatico di Windows, la finestra «EdgeAgent · Operatore» chiede nome e cognome. Il campo è sempre vuoto e senza suggerimenti; gli spazi sono normalizzati. «Esci» chiude l’app prima di aprire l’archivio.
- Il primo avvio di cattura usa il nome appena dato. Ogni avvio successivo lo chiede di nuovo; senza nome la cattura non parte.
- Un secondo lancio con l’app già aperta mostra la finestra e chiede il nome. Senza risposta l’operatore resta non indicato e la cattura si ferma.
- L’intestazione mostra sempre «Operatore: Nome Cognome» con «Cambia operatore».
- L’operatore firma acquisizioni, correzioni, decisioni, esclusioni, versioni e sessioni. Ogni sessione registra anche l’utente Windows, visibile nello Storico versioni e non nell’Excel. I record precedenti leggono «non registrato».
- La modalità di verifica automatica (`EDGE_AGENT_SMOKE=1`) firma «verifica automatica».

**Esportazione di emergenza.** `--recovery-export CARTELLA --operatore "Nome Cognome"`, in qualsiasi ordine. Senza un nome valido il comando esce con codice 2 e non crea la cartella. Ogni pratica riceve una versione `parziale-emergenza` firmata da quel nome; se l’archivio non scrive, una copia non registrata. Il riepilogo riporta «Operatore:» e, per pratica, versione, file e blocchi senza NDG.

**Log e Storico versioni.** `edge-agent.log` riporta operatore, pratica, versioni, numeri di acquisizione e nomi dei campi, mai valori, motivi o NDG. In **Dati estratti** «Storico versioni» mostra in sola lettura le schede Export (con lo SHA-256 del file), Acquisizioni, Correzioni, Decisioni ed esclusioni e Sessioni.

### Alternative valutate

- **Un record per pratica riscritto a ogni modifica.** Una scrittura sostituisce tutto lo storico: un errore o una manomissione cancella il passato senza traccia.
- **Contare i file nella cartella per numerare le versioni.** Una cartella diversa o un file cancellato riporterebbe indietro il numero.
- **Ricordare l’ultimo operatore.** Sulla postazione condivisa firmerebbe con il nome di chi ha lavorato prima.
- **Solo l’utente Windows.** Spesso l’account è condiviso e non identifica chi lavora.

### Conseguenze e verifica

- **Compatibilità.** Le build precedenti rifiutano un archivio che contiene voci `practice/` («Versione dell’archivio delle sessioni non riconosciuta»). Dopo l’aggiornamento, per tornare a una build precedente serve una copia storica precedente all’aggiornamento.
- **Spazio.** Ogni lettura attribuita aggiunge una voce di poche centinaia di byte, conservata con l’archivio.
- **Fuori dal codice.** La conservazione del registro e l’informativa agli operatori sul tracciamento vanno concordate con la banca.

`tests/test_recovery_store.py` verifica il rifiuto della sostituzione e della cancellazione delle voci. `tests/test_practice_versions.py` verifica la catena interrotta e le voci precedenti alla catena. `tests/test_practice_export.py` verifica versioni, esiti, SHA-256, ID dell’export, proprietà del file, foglio «Versioni» senza correzioni intermedie, copie non registrate registrate al riavvio e log senza valori. `tests/test_grab_versions.py` verifica numerazione, migrazione e voce di ripristino. `tests/test_operator_dialog.py`, `tests/test_operator_window.py` e `tests/test_edge_agent_startup.py` verificano la finestra dell’operatore, la richiesta a ogni cattura e al rilancio, l’intestazione e l’avvio annullato. `tests/test_recovery_export.py` verifica `--operatore`, le versioni di emergenza e la copia non registrata.
