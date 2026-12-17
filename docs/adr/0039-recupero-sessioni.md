# 0039 — Durabilità delle catture e recupero locale

**Accettata il 2026-11-26 · Aggiornata il 2026-12-17**  
Decisione autonoma implementata in `recovery_store.py`, `session_frames.py`, `recovery_history.py` e `local_extraction_client.py`.

## Problema e unità di recupero

Un arresto durante una lettura o una correzione non deve obbligare a ricostruire la navigazione. Prima della conferma il client registra (sessione, progressivo), pixel PNG e metadati. Il risultato `R1` sostituisce il pendente `P1` nello stato corrente. Al riavvio ripartono i pendenti, con lo stesso [ordine](0046-processo-locale-di-estrazione.md). Conservare solo i risultati perderebbe il lavoro in volo.

Il formato esteso include firma della testata, scelta testuale della vista, `CaptureStamp` con revisione, digest e requisiti, e `CaptureOrigin` con istante e operatore quando presenti. Le [Note](0064-doppia-lettura-nota.md) possono portare due immagini nel contenuto `N1`. Il lettore riconosce le intestazioni più corte. Una vecchia build può rifiutare i nuovi pendenti, le chiavi `practice/` o `review_acceptance/`. Per il ritorno di versione serve una copia precedente compatibile.

## Transazione e protezione

- Un lock di sistema limita l’archivio a uno scrittore. SQLite collega con `ATTACH` primario, replica e marcatori di revisione in un’unica transazione con journal di rollback e sincronia `EXTRA`. Copiare periodicamente un database aperto non darebbe lo stesso confine di commit. All’apertura si confrontano identità, revisioni, checksum e decifrabilità.
- I payload usano DPAPI dell’utente su Windows, AES-GCM e file chiave privato su POSIX. Le chiavi logiche indicano servizio, sessione e progressivo. La GUI scrive le bozze fuori dal thread grafico e segnala le scritture pendenti. Conferma della [correzione](0056-export-per-pratica-tra-sessioni.md) e rimozione della bozza sono atomiche.
- Primario nel profilo e replica predefinita in `backup/` accanto all’app. Uno storico separato nella destinazione della replica ruota tre copie solo dopo creazione e verifica. Il ripristino esplicito usa una nuova directory e lascia un marcatore per il [registro](0057-versioni-export-acquisizioni-operatore.md).

## Limiti

Una replica sul medesimo dispositivo non copre la perdita del disco. Scrittura effettiva, disponibilità delle chiavi e guasto fisico vanno verificati sull’installazione. L’Excel pubblicato e un eventuale temporaneo dopo arresto richiedono protezione della cartella di destinazione.

[Procedure e prove di arresto](../recupero-sessioni.md) · [Transazioni](../../tests/test_recovery_store.py) · [Replay](../../tests/test_session_recovery.py) · [Storico](../../tests/test_recovery_history.py) · [Formato](../../tests/test_session_frames.py)
