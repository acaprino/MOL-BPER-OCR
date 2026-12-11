# 0057 — Operatore dichiarato ed export completo per pratica

- **Stato:** Accettato
- **Data della decisione:** 2026-12-11
- **Sostituisce:** [0052](0052-verifica-prima-dell-export.md) e [0055](0055-excel-parziale-riconoscibile.md): «Esporta parziale» richiede ora un motivo ed è una versione della pratica; la regola «un solo foglio = export completo» vale solo per l’Excel per sessione delle righe senza numero pratica.
- **Interessa:** `src/edge-agent/operator_identity.py`, `src/edge-agent/operator_dialog.py`, `src/edge-agent/edge_agent.py`, `src/edge-agent/ui/main_window.py`, `src/edge-agent/ui/shell.py`, `src/edge-agent/ui/workbook_export.py`, `src/edge-agent/ui/practice_dialogs.py`, `src/edge-agent/practice_export.py`, `src/edge-agent/local_extraction_client.py`, `src/edge-agent/recovery_export.py`
- **Test:** `tests/test_operator.py`, `tests/test_edge_agent_startup.py`, `tests/test_practice_versioning.py`, `tests/test_workbook_export_coverage.py`, `tests/test_recovery_export.py`
- **Correlati:** [0056](0056-registro-della-pratica-e-versioni.md) · [0039](0039-recupero-sessioni.md) · [0043](0043-stato-pratica-e-blocco-cattura.md)

## Contesto

L’ADR 0052 lasciava all’operatore la scelta di esportare con viste obbligatorie mancanti. L’ADR 0055 marcava il file parziale al suo interno. Restava però un Excel per sessione, senza autore: la banca riceveva più file della stessa pratica e non poteva sapere quale fosse quello completo, né chi l’avesse prodotto.

## Decisione

### Operatore

- A ogni avvio, dopo il controllo dei modelli e prima di aprire l’archivio, la finestra **EdgeAgent · Operatore** chiede nome e cognome. Il campo parte vuoto, senza suggerimenti. **Esci** chiude l’app. Vale anche con `--tray --autostart` e con l’avvio automatico di Windows.
- Il nome si chiede di nuovo prima di ogni cattura; quello digitato all’avvio vale per la prima, così l’avvio automatico non lo chiede due volte. Si chiede anche quando l’istanza aperta viene rilanciata: senza un nome la cattura si ferma e l’operatore resta «non indicato». Il client rifiuta un’acquisizione senza operatore.
- L’intestazione mostra sempre l’operatore e il comando **Cambia operatore**.
- Gli spazi vengono normalizzati e servono almeno due parole. Accanto al nome si registra l’utente Windows (`DOMINIO\utente`).

### Export per pratica

- **Un file per pratica.** `pratica-<N>_v<K>.xlsx` unisce i dati di tutte le sessioni ammesse della pratica. Non sostituisce mai un file esistente.
- **Unione fra sessioni.** Per ogni vista (pagina sorgente dei campi) vince la sessione più recente che l’ha letta. Un campo che quella sessione non ha letto conserva il valore precedente. NDG e denominazione prendono l’ultimo valore letto. Se il valore nuovo contraddice una correzione di una sessione precedente, il dialogo di export e il foglio «Versioni» lo segnalano.
- **Completo.** È l’export ordinario. Viene rifiutato se restano letture in sospeso o da verificare, una cella con modifica da confermare o viste obbligatorie mancanti; il dialogo elenca cosa manca.
- **Vista non disponibile.** Una vista obbligatoria che la banca non mostra si dichiara con un motivo. Motivo e operatore vanno nel registro e nel foglio «Versioni».
- **Escludi sessione / Riammetti.** Una sessione che contraddice la pratica, per esempio con un NDG diverso, si esclude con un motivo e si riammette. Entrambe le azioni vanno nel registro.
- **Parziale.** Si può fare dalla GUI indicando un motivo. È una versione numerata, con il foglio **Stato export** che riporta letture, viste mancanti e motivo, e la parola `PARZIALE` nelle proprietà. Una vista presente con un campo vuoto o illeggibile si esporta così.
- **Non registrato.** Se l’archivio non scrive, la GUI propone un file `pratica-<N>_non-registrato-<id>.xlsx` marcato, che viene riconciliato al riavvio (ADR 0056).
- **Emergenza.** `--recovery-export CARTELLA --operatore "Nome Cognome"` esporta ogni pratica numerata come versione di tipo «emergenza», marcata PARZIALE. Se il registro non si scrive, il file esce come `…_emergenza-non-registrata-<id>.xlsx`. Senza `--operatore` il comando si rifiuta.
- **Righe senza numero pratica.** Le sessioni del 26/11 e quelle con solo l’NDG mantengono l’Excel per sessione, senza versione, finché le righe non vengono attribuite a una pratica. Quel file contiene solo le righe senza numero.
- **Riservatezza.** Nomi, motivi e valori si scrivono come testo (`data_type = "s"`). Il log riporta operatore, pratica, versione e nomi dei campi cambiati, mai i valori o i motivi.

## Alternative valutate

- **Ricordare l’ultimo operatore.** È comodo, ma il nome resterebbe quello di chi ha lavorato prima sulla postazione: le voci del registro attribuirebbero il lavoro alla persona sbagliata.
- **Vince la lettura con la confidenza più alta.** Una pratica cambia nel tempo: una lettura vecchia e sicura nasconderebbe il dato aggiornato.
- **Export parziale solo da riga di comando.** Bloccherebbe per sempre una pratica con un campo davvero illeggibile. Il motivo obbligatorio e la marcatura nel file rendono la scelta visibile a chi riceve l’Excel.

## Conseguenze e verifica

L’Excel per sessione delle pratiche numerate non esiste più: chi lo importava riceve ora un file per pratica, con la stessa doppia intestazione nel foglio **Dati Estratti**, seguito da **Stato export** se parziale e da **Versioni**.

`tests/test_operator.py` verifica la normalizzazione del nome, la finestra vuota e senza suggerimenti, la richiesta a ogni cattura, la cattura bloccata senza nome, il cambio operatore e il rilancio. `tests/test_edge_agent_startup.py` verifica che **Esci** chiuda l’app prima di aprire l’archivio, anche con `--tray --autostart`. `tests/test_practice_versioning.py` verifica l’unione per vista, il rifiuto dell’export completo, la vista non disponibile, il motivo obbligatorio, l’esclusione e la riammissione, le contraddizioni e l’Excel per sessione delle sole righe senza numero. `tests/test_workbook_export_coverage.py` verifica il dialogo della GUI. `tests/test_recovery_export.py` verifica l’export di emergenza versionato e l’obbligo di `--operatore`.
