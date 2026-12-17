# 0057 — Operatore, acquisizioni e versioni verificabili dell’Excel

**Accettata il 2026-12-11 · Aggiornata il 2026-12-17**  
Integra 0060 accettata. Implementata in `operator_identity.py`, `operator_dialog.py`, `practice_versions.py`, `recovery_store.py`, `local_extraction_client.py` ed `excel_export.py`. Per ogni nuova versione vale [0058](0058-nessun-export-parziale.md).

## Contesto e attribuzione

Account Windows condivisi e cartelle diverse impediscono di dedurre autore e progressivo dai file. La GUI richiede nome e cognome senza suggerimenti anche all’avvio in tray. Riusa la risposta per il primo avvio cattura, poi la richiede ai successivi e al rilancio. Il nome è dichiarato, senza autenticazione forte. L’utente Windows rimane nello storico locale.

Annullare al lancio iniziale interrompe l’avvio prima dell’archivio. Ritirare il nome al rilancio ferma la cattura e disabilita le pagine, senza perdere la coda. Fino alla nuova identificazione `OperatorRequired` impedisce correzioni, ripristini, decisioni, esclusioni, riammissioni e qualsiasi export, inclusa la copia non registrata. La tray richiede il nome. Storico e client di libreria inizializzati senza nome ammettono «non registrato». Lo smoke test indica «verifica automatica».

## Registro e invarianti

1. Nell’[archivio cifrato](0039-recupero-sessioni.md) ogni `practice/<N>/<indice>` ammette solo inserimento. Operatore e ora UTC accompagnano acquisizioni, correzioni prima/dopo, esclusioni di sessione, ripristini, riserve ed esiti. La verifica controlla sequenza e SHA-256 della voce precedente. È leggibile un prefisso storico senza catena. Una volta iniziata non può interrompersi.
2. Una lettura riceve `gN` quando attribuita alla pratica e lo conserva dopo esclusione o riavvio. La migrazione salva prima una copia e marca le letture storiche. Una riserva `vK` registra insieme numerazioni mancanti, sessioni, acquisizioni, valori, impronta della riga, file, identità dell’archivio e ID univoco di export.
3. La riserva fissa anche ambito, data, sessione, oggetto, scelta, motivo e autore delle decisioni su viste e letture. Le decisioni di sessione sono modificabili, la fotografia della versione resta invariata. Per vecchie versioni senza fotografia vale la ricostruzione fino alla loro data.
4. Si pubblica senza sovrascrivere. L’esito registra SHA-256 del file o classe dell’errore. Una riserva interrotta ha «esito non registrato». Nella stessa sequenza non si ricicla il numero. Un’impronta già esportata identifica la versione equivalente.

## Contenuto, conseguenze e rischi

Il foglio Versioni espone differenze tra versioni, acquisizioni, sessioni, decisioni sulle viste e sulle letture, motivi e operatori. Le correzioni intermedie restano nello storico locale. Proprietà del file con `pef:<N>:v<K>`, ultimo autore, ID di export e identità archivio. Il log tecnico evita valori dei campi, motivi e NDG.

La catena rileva buchi interni e alterazioni, ma da sola non rileva il taglio della coda. Dopo ripristino il marcatore `ripristino.json` genera una voce per pratica al primo avvio. La copia mantiene l’identità e può riemettere lo stesso numero. Per distinguere file usare ID di export e SHA-256. Da concordare con la banca conservazione, accessi e informativa agli operatori.

[Recupero](../recupero-sessioni.md) · [Operatore](../../tests/test_operator_window.py) · [Versioni](../../tests/test_practice_versions.py) · [Migrazione](../../tests/test_grab_versions.py) · [Integrità](../../tests/test_recovery_store.py)
