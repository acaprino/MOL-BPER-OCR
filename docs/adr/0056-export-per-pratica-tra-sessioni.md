# 0056 — Un Excel per pratica PEF, completo e unito tra le sessioni

- **Stato:** Accettato
- **Data della decisione:** 2026-12-11
- **Sostituisce in parte:** [0052](0052-verifica-prima-dell-export.md) («l’operatore può proseguire» con viste mancanti) e [0055](0055-excel-parziale-riconoscibile.md) (nome `pratiche_<data>-PARZIALE.xlsx` proposto dalla GUI), per le pratiche con numero PEF. Per le righe senza numero PEF le due decisioni restano valide.
- **Interessa:** `src/edge-agent/local_extraction_client.py`, `src/edge-agent/practice_consolidation.py` (`consolidate_practice()`), `src/edge-agent/practice_versions.py` (`PracticeExportStatus`, `contradicted_corrections()`), `src/edge-agent/capture_navigation.py`, `src/edge-agent/ui/workbook_export.py`, `src/edge-agent/ui/data_table_tab.py`, `src/edge-agent/ui/capture_tab.py`, `src/edge-agent/ui/navigation_card.py`, `src/edge-agent/workers/capture/bper_capture_worker.py`, `src/edge-agent/recovery_export.py`
- **Test:** `tests/test_practice_export.py`, `tests/test_practice_across_sessions.py`, `tests/test_practice_coverage.py`, `tests/test_workbook_export_coverage.py`, `tests/test_practice_data_tab.py`, `tests/test_recovery_export.py`, `tests/test_bper_capture_lifecycle.py`
- **Correlati:** [0033](0033-correzioni-ed-export.md) · [0039](0039-recupero-sessioni.md) · [0043](0043-stato-pratica-e-blocco-cattura.md) · [0053](0053-righe-soggetto-come-tuple.md) · [0057](0057-versioni-export-acquisizioni-operatore.md)

## Contesto

Una pratica PEF viene spesso acquisita in più sessioni: l’operatore apre il fascicolo, lo lascia, lo riprende il giorno dopo. L’Excel era per sessione. La stessa pratica usciva in più file, ognuno con una parte dei dati, e nessun file diceva quale fosse quello buono. L’[ADR 0052](0052-verifica-prima-dell-export.md) lasciava esportare anche con viste obbligatorie mancanti; l’[ADR 0055](0055-excel-parziale-riconoscibile.md) rendeva riconoscibile il file parziale, ma non impediva di consegnarlo come se fosse il risultato.

## Decisione

**Un file per numero PEF.** «Esporta pratica N» scrive `pratica-<N>_v<K>.xlsx`, una riga e 45 colonne, con i dati di tutte le sessioni che hanno letto la pratica. Il numero di versione è descritto nell’[ADR 0057](0057-versioni-export-acquisizioni-operatore.md). Un file esistente non viene mai sovrascritto: l’operatore sceglie un’altra cartella.

**Unione tra sessioni.**

- Dentro una sessione ogni campo è scelto con `pick_best()`, come nella riga della sessione.
- Tra sessioni vince la sessione che ha letto il campo più di recente, non la confidenza più alta: la pratica può cambiare tra una sessione e l’altra. Una sessione che non legge il campo non cancella il valore di un’altra.
- `stato` e `fase` letti dall’elenco seguono l’ora di acquisizione. Le righe dei soggetti si fondono per soggetto ([ADR 0053](0053-righe-soggetto-come-tuple.md)).
- Le correzioni dell’operatore valgono per la pratica, non per la sessione: vince l’ultima. Una lettura acquisita dopo una correzione che legge un altro valore non la sostituisce, ma è segnalata nel riepilogo della pratica e nel dialogo di export («Letture successive diverse dalla correzione dell’operatore»).

**Export completo solo se la pratica è completa.** Il dialogo «Pratica non completa» elenca cosa manca: letture in sospeso o da verificare, viste obbligatorie da acquisire, NDG diversi tra sessioni, modifiche non confermate, archivio non scrivibile. Offre ciò che sblocca la pratica:

- **«Vista non disponibile: <vista>…»** con motivo obbligatorio, per una vista che la banca non mostra. Il motivo resta nello storico e nel foglio «Versioni».
- **«Escludi Sessione N…»** con motivo obbligatorio, quando una sessione ha letto la pratica su un NDG diverso. Una sessione esclusa resta consultabile con la sua riga in sola lettura e si può riammettere.
- **«Esporta parziale…»** con motivo obbligatorio: scrive `pratica-<N>_v<K>-PARZIALE.xlsx`, versionato, con il foglio «Stato export» che riporta i blocchi e il motivo.
- **«Salva copia non registrata…»** quando l’archivio non scrive ([ADR 0057](0057-versioni-export-acquisizioni-operatore.md)).

**Righe senza numero PEF.** Le sessioni lette prima del numero PEF tengono l’Excel per sessione, non versionato, con le regole degli ADR 0052 e 0055.

**Dove l’operatore lo vede.**

- In **Dati estratti** il pulsante diventa «Esporta pratica N» sulla riga di una pratica, con «Storico versioni» e il riepilogo: ultima versione, modifiche dopo l’export, viste mancanti, sessioni in cui la pratica è presente.
- La **Guida alla pratica** mostra «Pratica N presente anche in Sessione …» e «Per l’export completo mancano: …».
- All’avvio la sessione di cattura proposta è «Nuova sessione». Le sessioni recuperate restano nell’elenco, con la data.
- Se l’operatore consulta una sessione diversa da quella in cattura, una barra lo dice e riporta alla sessione di cattura.
- La chiusura con pratiche non esportate le elenca come «Pratica N».

**Esportazione di emergenza.** `--recovery-export` scrive un file `-PARZIALE` versionato per ogni pratica e l’Excel per sessione delle righe senza numero ([ADR 0057](0057-versioni-export-acquisizioni-operatore.md)).

## Alternative valutate

- **Un Excel per sessione, con le pratiche ripetute.** È il comportamento precedente: più file per la stessa pratica e nessun file completo.
- **Confidenza più alta tra sessioni.** Una lettura vecchia ma nitida vincerebbe su una recente di un dato cambiato.
- **Export forzato senza motivo.** Il file parziale non direbbe perché è stato consegnato così.

## Conseguenze e verifica

La guida della singola sessione chiede ancora le viste acquisite altrove. La scheda dice cosa manca all’export completo della pratica.

`tests/test_practice_export.py` verifica l’unione tra sessioni, il valore più recente, la segnalazione delle letture che contraddicono una correzione, i blocchi, l’esclusione e la riammissione. `tests/test_practice_across_sessions.py` verifica la regola di unione su letture costruite. `tests/test_workbook_export_coverage.py` verifica il dialogo «Pratica non completa», la vista non disponibile, l’esclusione, l’export parziale con motivo e il file esistente. `tests/test_practice_data_tab.py` verifica pulsanti, riepilogo, barra della sessione di cattura e celle in sola lettura.
