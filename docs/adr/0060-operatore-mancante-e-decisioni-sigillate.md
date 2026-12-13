# 0060 — Senza operatore non si firma, e ogni versione sigilla le decisioni che l’hanno resa completa

- **Stato:** Accettato
- **Data della decisione:** 2026-12-12
- **Completa:** [0057](0057-versioni-export-acquisizioni-operatore.md) (operatore non indicato dopo un rilancio; foglio «Versioni»; decisioni fuori dal registro) e [0059](0059-chiusura-letture-da-verificare.md) (letture chiuse in Coda dichiarate nell’Excel)
- **Interessa:** `src/edge-agent/local_extraction_client.py` (`OperatorRequired`, `operator_missing`, `export_practice()`), `src/edge-agent/ui/main_window.py`, `src/edge-agent/ui/shell.py`, `src/edge-agent/practice_versions.py` (`ExportEvent.decisions`, `plan_export()`, `version_sheet()`)
- **Test:** `tests/test_practice_export.py`, `tests/test_operator_window.py`, `tests/test_practice_versions.py`
- **Correlati:** [0056](0056-export-per-pratica-tra-sessioni.md) · [0058](0058-nessun-export-parziale.md)

## Contesto

La revisione del codice delle ADR 0056–0059 ha trovato tre punti in cui il risultato non manteneva la regola.

- **Firma senza nome.** Un secondo lancio con l’app aperta chiede chi sta lavorando. Con «Annulla» il nome veniva azzerato e la cattura si fermava, ma correzioni, decisioni ed export restavano attivi: il registro li firmava «non registrato».
- **Decisioni assenti dall’Excel.** Senza export parziale ([ADR 0058](0058-nessun-export-parziale.md)), «Accetta così» ed «Escludi questa lettura» ([ADR 0059](0059-chiusura-letture-da-verificare.md)) sono il modo in cui una pratica con un campo obbligatorio vuoto o una lettura fallita diventa completa. Il foglio «Versioni» riportava solo le decisioni sulle viste: chi riceveva il file non poteva saperlo.
- **Decisioni fuori dal registro.** Viste non disponibili, letture escluse e letture accettate stanno in record di sessione riscrivibili (`navigation/…`, `review_exclusion/…`, `review_acceptance/…`). La voce di una versione, in sola aggiunta e in catena, non diceva quali decisioni la rendevano completa.

## Decisione

**Senza operatore non si firma.** Un client a cui è stato dato un nome rifiuta, finché il nome manca, ogni azione che l’operatore firma: correzione e ripristino di un valore, decisione su una vista, esclusione o accettazione di una lettura, esclusione o riammissione di una sessione, export della pratica, copia non registrata ed Excel di sessione. L’errore è `OperatorRequired`. Nella finestra, finché l’operatore manca:

- l’intestazione mostra «Operatore: non indicato» e un avviso spiega come proseguire;
- le pagine (Cattura, Dati estratti, Coda, Mappa) sono disattivate;
- «Cambia operatore» e l’avvio della cattura chiedono il nome e sbloccano le pagine;
- l’export dall’area di notifica chiede prima il nome.

Un client costruito senza operatore, come nell’uso da libreria e negli archivi precedenti, continua a firmare «non registrato»: la finestra e l’esportazione di emergenza danno sempre un nome.

**Ogni versione sigilla le proprie decisioni.** La voce che riserva una versione contiene le decisioni sulle viste e sulle letture registrate fino a quel momento: ambito, data, sessione, oggetto, decisione, motivo e operatore. La voce è nel registro in sola aggiunta e nella catena di hash ([ADR 0057](0057-versioni-export-acquisizioni-operatore.md)): una decisione cambiata dopo non altera ciò che la versione dichiara. Le esclusioni di sessione sono già voci del registro.

**Il foglio «Versioni» le dichiara.** Accanto a «Decisioni sulle viste» il foglio ha la sezione «Decisioni sulle letture»: letture incomplete accettate e letture escluse, con motivo e operatore. Le due sezioni leggono le decisioni sigillate nella versione del file. Una versione riservata prima di questa decisione non le ha sigillate: per quella il foglio legge lo storico fino alla data della versione, come prima.

## Alternative valutate

- **Firmare «non registrato» e segnalarlo nello storico.** Lascia nel registro voci senza autore proprio quando alla postazione c’è una persona diversa.
- **Chiudere l’app se al rilancio non arriva un nome.** Fermerebbe anche le letture già in coda e toglierebbe la finestra a chi stava lavorando.
- **Spostare le decisioni di sessione nel registro della pratica.** Più completo, ma cambia il formato di tre record e il loro recupero. Sigillarle nella versione protegge il punto che conta: ciò che un file consegnato dichiara.
- **Riportare le letture chiuse solo nello Storico versioni.** Lo storico resta sulla postazione; il file viaggia.

## Conseguenze e verifica

- **Compatibilità.** Una voce di versione con le decisioni sigillate non si apre con le build precedenti a questa, come già per ogni nuovo contenuto del registro ([ADR 0057](0057-versioni-export-acquisizioni-operatore.md)). Le voci scritte prima si leggono ancora.
- **Limiti noti, non corretti qui.** Dopo `--recovery-restore` l’archivio ripristinato conserva la stessa identità e può riemettere un numero di versione già usato: le due versioni si distinguono per ID dell’export e SHA-256 del file. La catena rileva una voce modificata, tolta o spostata, non la rimozione delle ultime voci.
- Le decisioni di sessione restano riscrivibili fino al primo export che le sigilla.

`tests/test_practice_export.py` verifica che un operatore ritirato non corregga, non decida, non escluda, non accetti e non esporti, che un nuovo nome torni a firmare, che la versione sigilli la lettura accettata e la vista dichiarata, che il sigillo resti dopo un riavvio, che una decisione successiva non entri in una versione precedente e che il file dichiari la lettura accettata e quella esclusa. `tests/test_operator_window.py` verifica pagine disattivate, intestazione, sblocco con il nome ed export dall’area di notifica. `tests/test_practice_versions.py` verifica il sigillo nella voce, il ricaricamento, il rifiuto di un ambito sconosciuto, le voci precedenti al sigillo e le due sezioni del foglio.
