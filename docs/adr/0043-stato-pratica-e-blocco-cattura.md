# 0043 — Stato della pratica e blocco della cattura

- **Stato:** Accettato
- **Data della decisione:** 2026-12-03

## Contesto

L'operatore può ridimensionare la finestra PEF, lasciarla scoperta solo in parte oppure passare a un'altra applicazione. La guida deve indicare la vista disponibile e preservare la copertura della pratica anche quando la cattura si interrompe o una risposta arriva in ritardo.

## Decisione

Il classificatore localizza l'applicativo dal contenuto quando la finestra candidata del sistema operativo è insufficiente. Il worker riusa il rettangolo finché i bordi tengono. Se la finestra è tagliata dal bordo del monitor o coperta, la guida può riconoscere la vista visibile e attende che l'operatore scopra la finestra intera prima di accodarla.

Il catalogo `src/edge-agent/assets/workflow.json` collega le nove viste PEF al prototipo, al ruolo nella selezione della pratica, alle tappe del Navigatore e ai campi attesi. La macchina a stati distingue la vista osservata dalla copertura confermata. La pagina **Mappa** mostra entrambe e conserva la cronologia delle visite, inclusi i ritorni.

Durante una pratica attiva, il worker blocca le nuove acquisizioni se rileva un cambio incompatibile di contesto, un salto con viste mancanti o una schermata fuori dal flusso. Il dialogo sul monitor di cattura offre **Verifica e riprendi** o **Ferma cattura**. Alla ripresa, il worker attende un dettaglio valido per verificare l'identità. Le letture già accodate rimangono legate al contesto dello scatto. La guida descrive le azioni disponibili nelle diverse pause. [Navigazione](../navigazione-edge.md)

## Identità e copertura

La ricerca e lo scorrimento dell’elenco non aprono una pratica. Il dettaglio verifica il numero PEF: due fascicoli con lo stesso NDG hanno righe e checklist distinte. Ogni scatto conserva il contesto anche durante un cambio finestra o un replay. Le sessioni storiche mantengono il raggruppamento per NDG. Un numero incompatibile chiude il contesto e richiede una nuova verifica.

La guida propone la prossima vista utile considerando scheda applicativa, passo del Navigatore e scheda interna. Una visita completata resta rivisitabile. L'operatore può escludere un tooltip non applicabile al solo fascicolo corrente e ripristinarlo in seguito. [Casi operativi](../navigazione-edge.md) · [Test della guida](../../tests/test_capture_navigation_ui.py)

## Verifica

- [Localizzazione, bordi e finestra parziale](../../tests/test_screen_monitor.py)
- [Stato per pratica, salti e risposte tardive](../../tests/test_workflow_state_machine.py)
- [Copertura e cronologia in Mappa](../../tests/test_process_map.py)
- [Blocco, ripresa e conflitto di pratica](../../tests/test_bper_capture_lifecycle.py)
