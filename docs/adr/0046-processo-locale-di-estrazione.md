# 0046 — Isolamento del processo di estrazione

**Stato** · Accettata  
**Origine** · 03/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · nessuno

## Motivazione e scelta

Il lettore locale è isolato dalla GUI e ha concorrenza limitata. Un’inferenza bloccata deve poter terminare senza lasciare l’interfaccia in attesa indefinita.

## Conseguenze e limiti

La verifica sul pacchetto include arresto, riavvio e rilascio delle risorse. L’ordine di pubblicazione segue la decisione 0014.

<a id="adr-0046"></a>

## Isolare il lettore in un processo con concorrenza limitata

Un’estrazione lenta deve lasciare all’operatore la possibilità di cambiare vista. Un blocco del runtime del modello deve poter essere interrotto anche quando il lettore non risponde più. Il desktop accetta la cattura con un progressivo e delega l’inferenza a un processo figlio locale.

### Risorse e isolamento

Il processo carica una sola pipeline e la condivide fra i thread di lettura. Ogni screenshot in elaborazione ha un canale esclusivo. Un processo per screenshot replicherebbe i pesi. Un solo thread nell’interfaccia bloccherebbe Qt durante l’inferenza. Il limite `EDGE_AGENT_MAX_JOBS=auto` riserva una CPU logica quando possibile e ammette da uno a quattro lavori simultanei. Un intero positivo imposta un limite esplicito. [Servizio di estrazione](../../src/edge-agent/extraction_service.py)

### Cosa succede durante un guasto

| Evento | Comportamento |
|---|---|
| Inferenza lenta o invio dei pixel bloccato | La scadenza per tentativo comprende trasferimento e lettura. Alla scadenza il dispatcher termina il processo condiviso. |
| Processo caduto o terminato per scadenza | Le letture interrotte possono ripartire una volta sullo stesso progressivo. Il riavvio può interrompere anche letture sane contemporanee. |
| Il modello restituisce un errore applicativo | Il servizio propaga la causa. Il retry automatico del processo è riservato a interruzione e timeout. |

Con due catture successive, la seconda può finire prima che la prima abbia completato il retry. Il progressivo originale consente di pubblicarle nell’ordine corretto senza creare una nuova visita. Un riavvio dell’intera applicazione usa i pixel dell’archivio di recupero. [Ordine di pubblicazione](0014-acquisizione-per-visita-con-esito.md#adr-0013) · [Durabilità della cattura](0039-recupero-sessioni.md)

### Verifica

I test avviano un processo reale con lettori controllati. Verificano letture simultanee nello stesso PID, recupero dopo la morte del figlio, riuso del progressivo e rilascio del posto dopo un timeout ripetuto. [Processo e recupero](../../tests/test_edge_extraction_service.py) · [Timeout e coda](../../tests/test_edge_work_queue.py)
