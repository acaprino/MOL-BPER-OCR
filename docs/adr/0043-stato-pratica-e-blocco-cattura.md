# 0043 — Identità della pratica, blocchi e guida di cattura

**Stato** · Accettata  
**Origine** · 03/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0048, 0051, 0062

## Motivazione e scelta

Il contesto riguarda un numero pratica PEF verificato. L’NDG può ricorrere in fascicoli diversi e il Fondo può avere lo stesso identificativo per molti clienti. Il confronto della testata attiva evita di attribuire i campi a una scheda in secondo piano.

## Conseguenze e limiti

Un cambio di pratica può sospendere l’acquisizione. Una lettura incompleta o senza riscontro resta da verificare. La configurazione della postazione e le decisioni dell’operatore hanno durate diverse.

<a id="adr-0043"></a>

## Stato della pratica e blocco della cattura

Il classificatore localizza l'applicativo dal contenuto quando la finestra candidata del sistema operativo è insufficiente. Il worker riusa il rettangolo finché i bordi tengono. Se la finestra è tagliata dal bordo del monitor o coperta, la guida può riconoscere la vista visibile e attende che l'operatore scopra la finestra intera prima di accodarla.

Il catalogo `src/edge-agent/assets/workflow.json` collega le nove viste PEF al prototipo, al ruolo nella selezione della pratica, alle tappe del Navigatore e ai campi attesi. La macchina a stati distingue la vista osservata dalla copertura confermata. La pagina **Mappa** mostra entrambe e conserva la cronologia delle visite, inclusi i ritorni.

Durante una pratica attiva, il worker blocca le nuove acquisizioni se rileva un cambio incompatibile di contesto, un salto con viste mancanti o una schermata fuori dal flusso. Il dialogo sul monitor di cattura offre **Verifica e riprendi** o **Ferma cattura**. Alla ripresa, il worker attende un dettaglio valido per verificare l'identità. Le letture già accodate rimangono legate al contesto dello scatto. La guida descrive le azioni disponibili nelle diverse pause. [Navigazione](../navigazione-edge.md)

### Identità e copertura

La ricerca e lo scorrimento dell’elenco non aprono una pratica. Il dettaglio verifica il numero PEF: due fascicoli con lo stesso NDG hanno righe e checklist distinte. Ogni scatto conserva il contesto anche durante un cambio finestra o un replay. Le sessioni storiche mantengono il raggruppamento per NDG. Un numero incompatibile chiude il contesto e richiede una nuova verifica.

La guida propone la prossima vista utile considerando scheda applicativa, passo del Navigatore e scheda interna. Una visita completata resta rivisitabile. L'operatore può escludere un tooltip non applicabile al solo fascicolo corrente e ripristinarlo in seguito. [Casi operativi](../navigazione-edge.md) · [Test della guida](../../tests/test_capture_navigation_ui.py)

### Verifica

- [Localizzazione, bordi e finestra parziale](../../tests/test_screen_monitor.py)
- [Stato per pratica, salti e risposte tardive](../../tests/test_workflow_state_machine.py)
- [Copertura e cronologia in Mappa](../../tests/test_process_map.py)
- [Blocco, ripresa e conflitto di pratica](../../tests/test_bper_capture_lifecycle.py)

<a id="adr-0048"></a>

## Confrontare la testata della pratica con un’impronta senza OCR

Le viste di dettaglio di una pratica mostrano la stessa striscia sotto il menu: Abi, Tipo Pratica, N° Pratica e la barra dell’NDG. Il desktop ne calcola un’impronta sul frame grezzo normalizzato, prima del preprocess OCR, e la usa per due casi in cui il numero pratica letto dall’OCR manca. [Impronta della testata](../../src/edge-agent/header_signature.py)

### Che cosa risolve

| Caso | Prima | Ora |
|---|---|---|
| Una vista di un’altra pratica, senza numero letto, compare fra due letture della pratica A nello stesso contesto | Il frame anonimo veniva unito ad A e poteva vincere la fusione dei campi | Il frame con testata diversa da quelle di A resta non assegnato |
| Un frame non riconosciuto, per esempio una pagina in caricamento, compare fra due dettagli della stessa pratica | Il dettaglio successivo apriva un nuovo contesto e i frame anonimi del precedente restavano senza numero | Se ogni acquisizione del contesto ha mostrato la stessa testata e il dettaglio successivo la mostra ancora, il contesto prosegue |

### Uso asimmetrico dell’esito

Il confronto risponde «stessa», «diversa» o «non confrontabile».

- **«Stessa» unisce.** Il worker mantiene il contesto solo quando l’unico motivo della nuova selezione sono frame non riconosciuti e la testata coincide con quella dell’acquisizione precedente. Serve inoltre che ogni acquisizione del contesto abbia mostrato una testata uguale alla precedente. Un’acquisizione senza testata, come una vista scorsa o un tooltip, oppure non confermata, interrompe questa catena: potrebbe venire dalla scheda di un’altra pratica. Elenco, vista sconosciuta, cambio di finestra, pausa, blocco e scatto dopo un blocco richiedono la selezione come prima.
- **«Diversa» rifiuta soltanto un’unione.** Il consolidamento non unisce alla pratica N un frame in attesa la cui testata è diversa da quelle dei frame numerati di N nel contesto. In quel caso del segmento in attesa si uniscono solo i frame confermati come «stessa». Gli altri restano non assegnati, con o senza testata, perché un frame confermato prova soltanto sé stesso. Se due frame numerati della stessa pratica nel contesto risultano «diversa», la cattura non è stabile al pixel: per quella pratica «diversa» non rifiuta più nulla e i frame in attesa si uniscono come prima.
- **«Diversa» non blocca la cattura, non forza una selezione e non avvisa l’operatore.** «Non confrontabile» e impronta assente lasciano il comportamento precedente.

L’impronta viaggia con il frame: il worker la passa a `ingest_frame()`, l’archivio di recupero la salva come settimo elemento dell’intestazione `P1` e il risultato pubblicato la riporta in `_header_signature`. Le intestazioni precedenti, a tre, quattro e sei elementi, si leggono senza impronta. Il contrario non vale: una versione precedente non legge le catture in attesa a sette elementi, quindi tornare indietro di versione con catture in sospeso ne impedisce il recupero. L’esito e le distanze di ogni frame rifiutato vanno in `edge-agent.log`, una volta sola, mai nell’interfaccia. [Consolidamento](../../src/edge-agent/practice_consolidation.py) · [Worker](../../src/edge-agent/workers/capture/bper_capture_worker.py) · [Frame in attesa](../../src/edge-agent/session_frames.py)

### Misure

Sui 240 screenshot dell’archivio:

| Misura | Risultato |
|---|---|
| «Stessa» fra due pratiche diverse | 0 su 9.149 coppie, comprese coppie sintetiche dello stesso cliente con una sola cifra diversa |
| «Diversa» fra pagine della stessa pratica, catture stabili al pixel | 0 |
| «Diversa» fra pagine della stessa pratica, 9 pratiche ricampionate a ogni screenshot | 96 su 103 coppie |
| Tempo di calcolo per frame | circa 6 ms |

«Stessa» è quindi affidabile. «Diversa» è affidabile solo su catture stabili al pixel. Il preprocess OCR ingrandisce, affila e stira il contrasto: sull’immagine preprocessata le soglie misurate non valgono, per questo l’impronta si calcola sul frame grezzo.

### Questione aperta

I frame della VDI dal vivo potrebbero non essere stabili al pixel. In quel caso «diversa» comparirebbe anche fra pagine della stessa pratica. L’effetto sarebbe un numero minore di unioni: frame anonimi non assegnati e contesti non prolungati. Dati di una pratica non finirebbero in un’altra. Le righe di log permettono di misurare la stabilità sul campo.

### Verifica

I test usano due pratiche dell’archivio stabili al pixel e alla stessa scala. [Impronta](../../tests/test_header_signature.py) · [Consolidamento](../../tests/test_selected_practice_flow.py) · [Ciclo di cattura](../../tests/test_bper_capture_lifecycle.py) · [Frame in attesa](../../tests/test_session_frames.py)

<a id="adr-0051"></a>

## Verifica delle catture PEF

- Il numero di un dettaglio proviene dalla testata attiva. Una lettura senza numero può seguire un fascicolo già verificato se il contesto, l’impronta della testata e l’eventuale NDG concordano. Le letture senza riscontro rimangono da verificare.
- [Il catalogo del processo](../../src/edge-agent/assets/workflow.json) dichiara i campi minimi per vista, i tooltip facoltativi e i collegamenti della Mappa. Una lettura incompleta richiede verifica nell’export. Un elenco senza una riga identificata è una consultazione.
- Una cattura conserva progressivo, contesto, processo, revisione e campi richiesti prima di passare al lettore. Il recupero applica le regole registrate allo scatto. Una sessione appartiene a un processo. Le letture di stato e fase provenienti dall’elenco verificato seguono l’ordine degli scatti.
- Il lettore offline ha una sola acquisizione in lavorazione. La pubblicazione conserva l’ordine FIFO, compresi gli errori. Una lettura riuscita di Gestione Fidi può sostituire un timeout ancora privo di vista quando coincidono revisione del processo, pratica o contesto e impronta dei pixel.
- Il replay legge la prova associata al momento dello scatto. La verità di riferimento e il confronto delle righe usano il numero pratica. Le registrazioni precedenti prive del numero restano utilizzabili per misurare il riconoscimento delle viste.

### Test

Gli [scenari Gherkin](../../tests/features) verificano associazione, copertura, transizioni, retry e ordine di pubblicazione. Il [test del replay](../../tests/test_bper_live_harness.py) usa due numeri pratica con lo stesso NDG. I test di [recupero](../../tests/test_session_recovery.py) e [formato delle catture](../../tests/test_session_frames.py) coprono la compatibilità dell’archivio.

<a id="adr-0062"></a>

## Separare la configurazione della postazione dal lavoro sulla pratica

L’edge-agent passa al worker la configurazione letta da `config.ini`. I campi `fps` e
`window_title_contains` restano a carico di chi configura la postazione. L’estrazione
continua a funzionare in locale come previsto dall’[ADR 0041](0041-edge-agent-solo-offline.md).

In **Cattura** la guida indica il passo successivo. Lo scatto manuale compare durante la
cattura se il catalogo offre pagine selezionabili. Il registro conserva i dettagli tecnici.
Quando manca l’inquadratura, il riepilogo segnala la sospensione della cattura automatica
e indica come riportare PEF in primo piano.

In **Dati estratti**, **Vai al campo** e le intestazioni di gruppo seguono le cinque pagine
di origine, compresa la Scheda Privati. L’Excel conserva i quattro gruppi di esportazione,
l’ordine dei 45 campi e le etichette scelte dall’operatore. La ricerca filtra la vista.
NDG, denominazione e numero pratica restano fissi mentre si scorrono i campi.
L’operatore vede chi firma e quale pratica sta esportando. Restano valide le regole
per le [pratiche incomplete](0058-nessun-export-parziale.md).

### Verifica

- `tests/test_capture_tab.py` verifica i controlli disponibili, i parametri all’avvio e gli avvisi.
- `tests/test_capture_navigation_ui.py` copre le istruzioni lunghe e le azioni sulle viste.
- `tests/test_data_table_tab.py` copre il filtro e la selezione di un campo rinominato sulla stessa pratica.
- `tests/test_main_window.py` verifica la ripresa della sessione e la scorciatoia di esportazione.
