# 0014 — Visite, scatto manuale e pubblicazione in ordine

**Stato** · Accettata  
**Origine** · 11/09/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0015, 0013

## Motivazione e scelta

Una visita può generare più tentativi. Tenere separati stabilità della schermata ed esito del lettore permette di recuperare un errore senza moltiplicare gli scatti. L’operazione manuale entra nella stessa coda del worker.

## Conseguenze e limiti

Conservare il progressivo anche per timeout e fallimenti. L’ordine di pubblicazione è per sessione e può quindi trattenere una risposta pronta.

<a id="adr-0014"></a>

## Acquisire per visita e confermare l'esito dell'estrazione

- **Interessa:** `edge-agent/workers/capture/bper_capture_worker.py`
- **Test:** `tests/test_bper_capture_lifecycle.py`, `tests/test_bper_capture_framing.py`

Una **visita** è la permanenza di un'immagine normalizzata invariata. Prima del
preprocess il worker confronta dimensioni, modalità colore e digest BLAKE2b a 128
bit dei pixel. Un'identità diversa apre una nuova visita e resetta candidato e
tempo di stabilità, anche quando il router riconosce lo stesso nome pagina.
Questo confronto non usa una soglia percettiva: anche un piccolo cambiamento
visibile dell'NDG può riarmare la cattura.

Il pHash resta nel percorso di conferma del routing. Un duplicato può confermare
il candidato solo se il suo nome coincide con l'ultima pagina riconosciuta; la
permanenza minima di 2 secondi continua ad applicarsi. L'etichetta resta sostenuta
da una sola risposta del router, perché il duplicato conferma la permanenza dei pixel e lascia invariata l’etichetta.

L'ingest accettato porta la visita in attesa. Il worker registra
`(job_id, _capture_sequence) → (visita, pagina)` e attende l'esito. Finché i pixel
restano invariati, sia l'attesa sia il completamento bloccano nuovi invii automatici
e nuove chiamate al router. `captured_page_types` contiene soltanto i nomi delle
pagine elaborate senza errore e serve alla guida dell'operatore, non alla dedup del job.

- Il rifiuto dell'ingest non consuma la visita e riavvia l'intervallo di stabilità.
- `_status=ERROR` libera l'attesa solo se sequenza e visita corrispondono ancora
  alla cattura corrente. Prima del retry deve maturare un nuovo intervallo stabile.
- Un esito `NOT_BPER` fa ignorare la visita e sospende nuovi tentativi sugli stessi pixel (ADR 0042). Gli altri esiti completano la visita. Anche `ANCHOR_UNCERTAIN` può contenere
  campi utili di una schermata senza header: ripeterla automaticamente senza limite
  ripeterebbe la lettura locale degli stessi pixel.
- L'esito di una vecchia visita può aggiornare il riepilogo delle pagine elaborate,
  ma non libera né completa la cattura pendente di una visita successiva.

Gli esiti entrano nella coda descritta da [0015]. La registrazione della sequenza
precede il consumo dell'ack anche se il client termina prima che l'ingest ritorni.

### Alternative valutate

- **Mantenere il blocco per nome.** Impedisce il retry e le pratiche successive
  all'interno dello stesso job.
- **Riarmare soltanto con il pHash.** La somiglianza dell'intero layout può
  nascondere la variazione di poche cifre. Non è una misura di identità dei dati.
- **Ritagliare una banda fissa per l'NDG.** Reintroduce l'assunzione di una posizione
  dell'header valida per ogni inquadratura, già esclusa da [0010](0004-budget-retry-derivato-dalle-aree.md#adr-0010).
- **Riprovare a ogni frame dopo un errore.** Elimina l'attesa proprio durante un
  guasto e moltiplica i tentativi; il nuovo intervallo stabile limita la cadenza.

### Conseguenze e verifica

Tornare A → B → A permette una nuova acquisizione di A. Anche una modifica locale
che resta sotto la soglia pHash può aprire una visita. L'identità riguarda tutti i
pixel catturati: animazioni o altre variazioni ripetute fanno ripartire la stabilità,
possono ritardare l'acquisizione automatica e richiedere ulteriori chiamate di routing.
La scelta privilegia il rilevamento dei cambiamenti piccoli; «Acquisisci ora» resta
disponibile quando la schermata non si ferma. Una schermata immobile già pendente
o completata non paga una nuova estrazione automatica.

I test `test_small_identity_change_on_the_same_page_can_be_acquired` e
`test_returning_to_a_page_is_a_new_visit` proteggono il riarmo. Il caso
`test_stationary_page_is_not_rerouted_after_completion` verifica un solo ingest e
una sola route. Gli altri test del lifecycle coprono accodamento senza conferma,
errore e rifiuto recuperabili, ack vecchio e `ANCHOR_UNCERTAIN` senza ricatture
infinite. `test_an_unchanged_screen_is_acquired_without_a_second_route` mantiene
la conferma su frame invariato. I test usano camera, router e client controllati; non
misurano latenza, costo o stabilità visiva in una sessione bancaria reale.

[0015]: 0014-acquisizione-per-visita-con-esito.md#adr-0015

<a id="adr-0015"></a>

## Eseguire lo scatto manuale nel thread di cattura

- **Interessa:** `edge-agent/workers/capture/bper_capture_worker.py`
- **Test:** `tests/test_bper_capture_lifecycle.py`

Il worker possiede una `queue.Queue` per richieste manuali ed esiti estrattivi.
L'API pubblica `force_capture(page_name)` inserisce soltanto un comando, purché
l'arresto non sia già stato richiesto. `_capture_once()` consuma i comandi nel
thread di cattura; `_execute_manual_capture()` risolve la pagina, acquisisce il
frame e usa lo stesso percorso `_acquire()` della cattura automatica.

Lo scatto manuale bypassa routing e attesa di stabilità. Una richiesta per la
stessa pagina della visita già pendente non accoda una seconda estrazione; dopo
un successo la richiesta esplicita può invece acquisire di nuovo. Un giro che
ha gestito richieste manuali non aggiunge una cattura automatica nello stesso giro.

Se lo scatto manuale fallisce con `ERROR` e l'immagine resta invariata, il retry
dopo il nuovo intervallo stabile conserva la pagina scelta dall'operatore e i
metadati manuali (`confidence=0.0`, campi vuoti). Non eredita etichetta, confidenza
o campi di un routing automatico precedente, anche quando il manuale è il primo
scatto della sessione.

Anche `result_ready` usa la coda. Il collegamento `DirectConnection` esegue solo
`_queue_extraction_result()`, che copia job, sequenza e stato in una tupla accodata.
La modifica di visite, pending e guida avviene quando il ciclo consuma l'ack,
mai nel thread della pipeline o della UI. Questo gestisce anche un risultato
arrivato prima del ritorno di `ingest_frame()`.

`stop()` richiede l'arresto senza chiudere mss. Il flag viene controllato prima
del consumo dei comandi e dopo screenshot o routing, e `_acquire()` lo verifica
prima di accodare un frame. Il `finally` di `run()` chiude mss nel thread che lo
usa e scollega la ricezione degli esiti.

### Alternative valutate

- **Aggiungere soltanto un lock a `force_capture()`.** Impedisce parte della
  sovrapposizione, ma lascia screenshot e preprocess nella UI e non conserva la
  proprietà del contesto mss da parte del thread di cattura.
- **Usare soltanto un segnale Qt accodato.** Il ciclo personalizzato non consuma
  eventi Qt; richiederebbe una diversa organizzazione del worker.
- **Creare una seconda camera per il manuale.** Non risolve gli aggiornamenti
  concorrenti di dedup, stabilità e pending.

### Conseguenze e verifica

La UI invia rapidamente la richiesta; lo scatto avviene quando il ciclo la
raggiunge. Una chiamata router già in corso può ritardarlo: il worker termina il riconoscimento locale e cattura l'immagine presente quando viene eseguito. L'arresto impedisce
il successivo ingest dopo che il controllo torna al worker; non cancella chiamate
già partite né le estrazioni che proseguono nel pool.

`test_manual_request_waits_for_the_capture_thread` blocca la camera mentre la UI
richiede uno scatto: verifica che l'ingest attenda, che tutte le catture avvengano
in un solo thread diverso dal chiamante e che mss venga chiuso nello stesso thread.
`test_stop_discards_queued_manual_requests` verifica che uno stop prima di `run()`
non esegua i comandi pendenti. I test sul manuale durante pending e dopo successo
proteggono rispettivamente la coalescenza e il recupero esplicito. Sono verifiche
con `QCoreApplication` e camera controllata, senza avviare una GUI o un provider.
`test_first_manual_capture_retries_the_operator_page_after_error` e
`test_manual_retry_does_not_reuse_automatic_route_metadata` proteggono la pagina
scelta e i metadati del retry manuale.

<a id="adr-0013"></a>

## Pubblicare un prefisso contiguo per sessione

### Decisione

Due letture dello stesso job possono terminare in ordine inverso. All'accettazione il client assegna a ogni cattura un progressivo e conserva pagina e contesto. Se i risultati 0 e 2 sono pronti, pubblica 0. Quando arriva 1, pubblica anche 1 e 2. Un errore di estrazione occupa il suo posto. Ogni sessione avanza indipendentemente.

Il segnale di completamento permette al worker di confermare la visita. Per tabella ed Excel il client pubblica invece le righe consolidate da `PracticeEngine` nell'ordine degli scatti. Due valori a pari confidenza conservano così lo stesso vincitore anche dopo un riavvio. Il recupero conserva i progressivi ([0039](0039-recupero-sessioni.md)), il contesto identifica la pratica ([0043](0043-stato-pratica-e-blocco-cattura.md)).

### Verifica

[I test del client](../../tests/test_local_extraction_client.py) coprono completamenti fuori ordine, errori, job distinti e rifiuto di un invio dopo la chiusura.
