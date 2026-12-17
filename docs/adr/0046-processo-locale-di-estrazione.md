# 0046 — Isolamento del lettore e ordine di pubblicazione

**Accettata, documentata il 2026-12-03 · Aggiornata il 2026-12-17**  
Assorbe 0013 e la parte esecutiva di 0051. Implementata nel client offline.

## Problema e decisione

Il runtime di inferenza può bloccarsi mentre l’operatore cambia pagina. Tenerlo in Qt fermerebbe la finestra, replicare un processo per immagine moltiplicherebbe la memoria dei pesi. `LocalExtractionClient` assegna sessione, progressivo, pagina e contesto, [salva i pixel](0039-recupero-sessioni.md) e delega a `ExtractionService` in un processo figlio locale riutilizzabile.

**Una lettura offline alla volta.** Con `pipeline is None` il client crea servizio e pool con limite 1. I frame in coda aspettano prima che parta il timeout. Il servizio generico supporta più canali e una pipeline condivisa. `worker_limit` con `EDGE_AGENT_MAX_JOBS=auto` considera da uno a quattro lavori, riservando se possibile una CPU logica, oppure accetta un limite esplicito. Questa opzione interviene nel client con pipeline iniettata. I test concorrenti del servizio non descrivono il parallelismo del desktop.

## Invarianti ed effetti

- La scadenza per tentativo (`EDGE_AGENT_JOB_TIMEOUT_SECONDS`, 600 s di default) copre invio e inferenza. Il dispatcher può terminare il figlio e riprovare una volta dopo morte o timeout sullo stesso progressivo. In uso concorrente ne risentono anche gli altri canali. Un errore applicativo viene restituito al chiamante.
- Prima della pubblicazione si controllano formato del numero PEF, valori scalari e confidenze. Un risultato malformato diventa errore e permette alla coda di proseguire.
- L’esito conferma la [visita](0014-acquisizione-per-visita-con-esito.md). Per guida, tabella e file `PracticeEngine` pubblica per sessione il solo prefisso contiguo. Con 0 e 2 pronti espone 0, poi 1 e 2 quando 1 termina, anche in errore. Altre sessioni avanzano indipendentemente. Ripristino e parità di confidenza producono lo stesso ordine.
- Un timeout senza vista risolta di Fidi può essere superato da una lettura valida con stessa revisione, pratica o contesto compatibile e stessi pixel. Una somiglianza fra pagine non basta.

Il limite protegge il lettore, ma una lettura lenta può far crescere la coda. I tempi effettivi dipendono dalla postazione. [Processo](../../src/edge-agent/extraction_service.py) · [Test di arresto](../../tests/test_edge_extraction_service.py) · [Coda](../../tests/test_edge_work_queue.py) · [Ordine](../../tests/test_local_extraction_client.py) · [Recupero](../recupero-sessioni.md)
