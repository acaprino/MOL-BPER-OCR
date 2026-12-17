# Piano di correzione e collaudo di cattura e OCR

Base di lavoro `develop` · `10479a1` · 13 dicembre 2026

**Obiettivo.** Quando l'operatore cambia finestra, pratica o riga della tabella, ogni valore nell'Excel deve restare riconducibile alla pratica selezionata. Un operatore deve poter riconoscere una lettura dubbia, ripetere lo scatto e controllare il file prima della consegna.

## 1. Conservare le protezioni di develop

| Area | Regola in uso | Come verificare una regressione |
|---|---|---|
| Cattura | Il desktop usa il [lettore offline](adr/0041-edge-agent-solo-offline.md). La finestra può essere parzialmente visibile. | Coprire una parte di PEF, cambiare monitor e ripristinare la finestra. Controllare le pause e gli scatti effettivi nei [test della cattura](../tests/test_bper_capture_lifecycle.py). |
| Identità | Il dettaglio conferma il numero PEF. L'NDG è un riscontro sul cliente. La lettura conserva il contesto dello scatto. | Aprire A, accodare una nota, aprire B dello stesso cliente e tornare ad A. Ripetere con la testata illeggibile. Verificare l'[attribuzione delle letture](../tests/test_selected_practice_flow.py) e la [Coda](../tests/test_edge_work_queue.py). |
| Stato e dati | Stato e Fase seguono le letture dell'elenco in ordine di acquisizione. I soggetti si riconciliano per persona. | Invertire l'ordine dei risultati, cambiare Stato, spostare un soggetto. Controllare [l'ordine temporale](../tests/test_practice_across_sessions.py) e le [terne dei soggetti](../tests/test_subject_tuples.py). |
| Export | Il comando **Esporta pratica N** riunisce le sessioni della pratica. Il file ha 45 colonne dati e uno storico delle versioni. L'export parziale è disabilitato. | Confrontare [file esportato](../tests/test_practice_export.py) e [recupero](../tests/test_recovery_export.py). Una lettura irrisolta deve bloccare la pratica interessata. |

## 2. Correzioni aggiunte su questa base

| Problema riprodotto | Risultato atteso dopo la correzione |
|---|---|
| F1 da 100 euro e F2 da 900 euro generavano F1 da 900 euro. | I sei campi restano associati allo [stesso fido](adr/0056-export-per-pratica-tra-sessioni.md#adr-0061). Riaprire l'archivio ed esportare un fido diverso con rapporto mancante deve lasciare la cella vuota. |
| Un numero pratica non valido arrivava allo storico. Una confidenza fuori scala poteva prevalere. | Il client registra la lettura fallita prima del consolidamento. Il [test di recupero](../tests/test_local_extraction_client.py) verifica che la pagina successiva venga comunque elaborata. |
| La GUI Tkinter terminava il lavoro lasciando i pulsanti disabilitati. | Il thread della finestra riceve i risultati in ordine, riabilita i comandi e conserva la [selezione iniziale](../tests/test_gui_run_snapshot.py). |
| L'operatore poteva interpretare una nuova sessione come separazione dei fascicoli. | Il [manuale](manuale-utente.md#47-blocco-di-sicurezza-cattura-in-pausa) indica come verificare il numero in testata, nella coda e sul pulsante di export. |

## 3. Collaudo ancora da eseguire sul campo

Per ogni pacchetto candidato, usare il [playbook di collaudo Windows](playbook-edge-agent.md#collaudo-del-pacchetto-windows). Registrare gli esiti e le criticità nel [registro Edge Agent](problemi-edge-agent.md#come-aggiornare-il-registro), conservando il collegamento tra problema, correzione e prova.

1. **Riconoscimento.** Usare i [corpus HD versionati](../src/training/README.md) sulle dimensioni native previste, incluse finestre ridotte e ultralarghe. Separare i risultati per vista e dimensione. Riportare conteggi di pagine corrette, rifiutate e accettate per errore.
2. **Lettura.** Confrontare numero pratica, NDG, Stato, Fase, fido e importo con le annotazioni della stessa schermata. Riportare valori corretti, mancanti ed errati con il numero di osservazioni. Controllare i cambi di fase con colonna parzialmente coperta e l'inizio e la fine delle note a scorrimento.
3. **Postazione Windows e VDI.** Ripetere il cambio A → B → A con lo stesso NDG, due schede nello stesso browser, perdita di monitor e ripresa dopo arresto. Usare pratiche sintetiche. Confrontare Coda, Dati estratti, file Excel e storico delle decisioni. Fermare il collaudo se un dato di B entra nel file di A.

La suite automatica verifica il comportamento sulle casistiche disponibili. La precisione OCR sulle diverse dimensioni di finestra richiede il corpus di misura e va riportata separatamente.
