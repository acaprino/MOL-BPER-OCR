# Registro problemi Edge Agent

Prima rilevazione del 13 dicembre 2026 su Windows, ramo `develop`, base `ce961d4`. Le priorità indicano l’ordine di intervento proposto. Per chiudere una voce, registrare la versione provata, la data e l’esito della verifica indicata.

**Il pacchetto del 13 dicembre non è pronto per la distribuzione.** La copia installata è stata riparata. Lo ZIP originale contiene ancora il difetto EA-01. Le correzioni nei sorgenti attendono la verifica su un nuovo eseguibile.

## Prima del prossimo rilascio

| ID e stato | Problema e riscontro | Verifica per chiuderlo |
|---|---|---|
| EA-01 · Riparato in locale | **Zero acquisizioni in due sessioni.** Mancano le estensioni native di TorchVision nella cartella e nello ZIP. Il registro mostra `operator torchvision::nms does not exist`, `disabled=True` e zero prototipi. | Estrarre il nuovo ZIP su Windows senza ambiente Python. Verificare che il riconoscimento carichi 9 viste, che una schermata PEF entri in coda e che il risultato sia registrato sulla pratica attesa. |
| EA-02 · Corretto nei sorgenti | **Cattura apparentemente attiva senza riconoscimento.** Il ciclo indicava 3 fotogrammi al secondo anche dopo l’errore. La causa era visibile solo espandendo il Registro attività. | In una copia di prova senza estensione, verificare avviso critico, causa in `edge-agent.log`, cattura ferma e nessun riavvio automatico. Ripetere con il pacchetto integro. |
| EA-03 · Aperto | **Possibile falso positivo fuori da PEF.** Durante il passaggio dal terminale al browser sono comparsi candidati «Colonne estese» su una finestra di circa 1129 × 635. Nessuno è entrato in coda in quell’intervallo. | Ripetere con finestre estranee a contenuto sintetico, ferme oltre la soglia di stabilità. Correlare finestra, area letta e decisione. Verificare che nessuna immagine estranea venga accodata o attribuita. |
| EA-04 · Aperto | **L’Elenco cambia etichetta con l’inquadratura.** In Edge massimizzato le viste 1, 2 e 3 sono state tutte chiamate «Colonne estese». Durante una prova a schermo intero l’elenco scorso è stato classificato «Gestione Fidi e Garanzie». | Provare le tre viste ferme, controllando posizione della barra e presenza del tooltip. Incrociare finestra normale, massimizzata e F11 con bordo acceso e spento. Controllare vista salvata e copertura. Ripetere sulle dimensioni native del [corpus HD](../src/training/README.md). |
| EA-05 · Da verificare | **Letture concluse senza registrazione sulla pratica.** Nel secondo giro le sequenze 2 e 3, colonne estese e tooltip, hanno esito OCR `OK` ma nessun numero di acquisizione. Il numero PEF può uscire dalla tabella quando si scorre. | Confrontare lo stato in Coda, la visibilità del numero e lo storico dopo l’apertura del dettaglio. Ripetere con una riga, più righe e due pratiche dello stesso cliente. Una lettura senza identità certa deve restare fuori dalla pratica. Verificare che la guida spieghi come recuperare la vista mancante. |

## Altri problemi da affrontare

| ID e stato | Problema e riscontro | Verifica per chiuderlo |
|---|---|---|
| EA-06 · Aperto | **Attesa alla prima lettura.** Dall’ingresso in coda al primo esito sono passati 59 s nel primo giro e 71 s nel secondo. Nel primo giro la sola inferenza segnalava 6,1 s. La coda è cresciuta prima della prima risposta. | Separare avvio del processo, caricamento dei modelli, attesa, inferenza e pubblicazione. Misurare a freddo e a caldo sulla stessa macchina. Verificare che l’operatore distingua preparazione, attesa e arresto. |
| EA-07 · Corretto nei sorgenti | **Errore al secondo avvio.** Alle 16:18:42 il log riporta `RuntimeError: wrapped C/C++ object of type QLocalSocket has been deleted` in [single_instance.py](../src/edge-agent/single_instance.py). Il dialogo operatore poteva far eliminare la connessione prima dell’ultima chiamata. Ora la chiusura precede il dialogo. La prima sessione aveva già fallito prima del rilancio. | Con il prossimo eseguibile Windows avviare due volte l’app e lasciare aperto il dialogo operatore mentre il secondo processo si chiude. Provare conferma e annullamento. Verificare una sola istanza, una richiesta operatore e nessuna eccezione. |
| EA-08 · Da verificare | **Avviso di 727 token su un limite di 512** durante la prova di Gestione Fidi. La lettura è terminata con esito `OK`. [Il lettore divide la sequenza](../src/training/model.py) prima dell’inferenza. Non è accertata una perdita di dati. | Con un esempio sintetico lungo controllare tutte le porzioni passate al modello, le parole al confine e i campi finali rispetto ai valori attesi. Distinguere il conteggio iniziale da un effettivo superamento del limite. |

## Come ripetere il collaudo

Usare l’[emulatore locale](../bper-emulator/README.md), il profilo sintetico `demo` e un archivio di prova separato. Monitor 1 da 1920 × 1200, Edge massimizzato da 1920 × 1160 oppure F11. Il client è offline, con 3 fotogrammi al secondo. Attendere la conferma di ingresso in coda prima di cambiare vista. Il profilo offre le viste 1–6, 8 e 9. «Note a Istruttoria» è fuori catalogo. «Note da Richiesta» è la vista 9.

| Prova | Sequenza e condizioni | Riscontro |
|---|---|---|
| Prima della riparazione | Avvii della cattura alle 15:51 e 16:18. | Entrambe le volte il riconoscimento era disabilitato. Nessuna lettura. |
| A · Bordo attivo | 4 → 5 → 9 → 6 → 8 → 1 → 2 → 3, poi prove di inquadratura e ritorno alla vista base. Una richiesta manuale con «Acquisisci ora». | 13 letture con esito `OK`, incluse le ripetizioni. 9 registrate sulla pratica attesa, 7 viste distinte. La vista base è stata registrata manualmente. |
| B · Bordo disattivato solo nella copia di prova | Vista 1 in finestra massimizzata, poi F11 e 1 → 2 → 3 → 4 → 5 → 6 → 8 → 9. Tutti gli scatti automatici. | 9 letture con esito `OK`, 7 registrate sulla pratica attesa. A schermo intero le tre viste dell’Elenco hanno ricevuto le tre etichette corrette. Il primo scatto massimizzato era ancora etichettato come vista 2. |

Complessivamente, **22 letture, 16 registrate e 6 senza registrazione**. Tutte le registrazioni riportavano il numero della pratica sintetica attesa. Il conteggio include le ripetizioni. Restano da verificare i singoli campi e il file Excel. I due giri non misurano l’accuratezza del modello e non giustificano un vincolo su dimensione o modalità della finestra.

Controllare la vista visibile prima di confrontarla con l’etichetta del client. Con «Note a Istruttoria» aperta l’indirizzo è rimasto su `#5`. Il [simulatore](../bper-emulator/site/detail.js) mantiene intenzionalmente l’ultima vista di cattura. Nella [Coda](../src/edge-agent/ui/queue_tab.py) distinguere «Navigazione · nessuna pratica individuata» da «Letta · pratica da associare» e «Lettura incompleta · da riacquisire».

## Riparazione e prove di regressione

Nell’installazione mancavano `_C_stable.pyd`, `image_stable.pyd` e cinque DLL. I sette file sono stati ripristinati dalla stessa distribuzione TorchVision 0.29.1 e verificati con gli SHA-256 del suo `RECORD`. Il programma già aperto deve uscire con **Ctrl+Q** e ripartire per ricaricarli. La X può lasciarlo nell’area di notifica.

Lo [spec di PyInstaller](../edge_agent.spec) ora raccoglie i binari di TorchVision. La [creazione dello ZIP](../tools/package_portable.py) controlla l’estensione nativa prima di sostituire l’archivio. Il [worker](../src/edge-agent/workers/capture/bper_capture_worker.py) interrompe la cattura e segnala il mancato avvio del riconoscimento. Copertura nei [test del pacchetto](../tests/test_portable_backup.py) e nei [test della cattura](../tests/test_capture_resilience.py).

Il 13 dicembre su Modal, per EA-01 e EA-02, la prova iniziale ha prodotto i tre fallimenti attesi. Dopo la correzione sono passati 233 test mirati. Nella suite rapida sono passati 2.669 test, con 28 saltati, 61 esclusi e due avvisi di deprecazione. Queste prove non sostituiscono il collaudo del prossimo ZIP su Windows.

Per EA-07 il [test del secondo avvio](../tests/test_daemon_services.py) ha confermato su Modal che la risposta arrivava ma la connessione restava aperta per tutta la durata del dialogo. Dopo la modifica sono passati 50 test di avvio e operatore, con copertura del 93% di `single_instance.py`.

Per il collaudo delle pratiche seguire il [piano di correzione e collaudo](piano-correzioni-ocr.md) e le [regole di attribuzione](navigazione-edge.md). Conservare qui gli esiti aggregati, senza nominativi, schermate o dati delle pratiche.
