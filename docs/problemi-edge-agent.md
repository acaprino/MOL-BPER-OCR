# Registro problemi Edge Agent

Prima rilevazione del 13 dicembre 2026 su Windows, ramo `develop`, base `ce961d4`. Le priorità indicano l’ordine di intervento proposto. Per chiudere una voce, registrare la versione provata, la data e l’esito della verifica indicata.

**Il pacchetto del 13 dicembre non è pronto per la distribuzione.** La copia installata è stata riparata. Lo ZIP originale contiene ancora il difetto EA-01. Le correzioni nei sorgenti attendono la verifica su un nuovo eseguibile.

**Rischio di dati incompleti anche con export riuscito.** In `sim-005` l’Excel v1 riportava solo l’anteprima della nota. Aprire il pannello «Nota della richiesta» prima dello scatto e confrontare anche l’ultima riga con il testo originale. Se la nota è già stata acquisita compressa, acquisirla di nuovo espansa e verificare la versione successiva. Dettagli in EA-11.

## Prima del prossimo rilascio

| ID e stato | Problema e riscontro | Verifica per chiuderlo |
|---|---|---|
| EA-01 · Riparato in locale | **Zero acquisizioni in due sessioni.** Mancano le estensioni native di TorchVision nella cartella e nello ZIP. Il registro mostra `operator torchvision::nms does not exist`, `disabled=True` e zero prototipi. | Estrarre il nuovo ZIP su Windows senza ambiente Python. Verificare che il riconoscimento carichi 9 viste, che una schermata PEF entri in coda e che il risultato sia registrato sulla pratica attesa. |
| EA-02 · Corretto nei sorgenti | **Cattura apparentemente attiva senza riconoscimento.** Il ciclo indicava 3 fotogrammi al secondo anche dopo l’errore. La causa era visibile solo espandendo il Registro attività. | In una copia di prova senza estensione, verificare avviso critico, causa in `edge-agent.log`, cattura ferma e nessun riavvio automatico. Ripetere con il pacchetto integro. |
| EA-03 · Aperto | **Possibile falso positivo fuori da PEF.** Durante il passaggio dal terminale al browser sono comparsi candidati «Colonne estese» su una finestra di circa 1129 × 635. Nessuno è entrato in coda in quell’intervallo. | Ripetere con finestre estranee a contenuto sintetico, ferme oltre la soglia di stabilità. Correlare finestra, area letta e decisione. Verificare che nessuna immagine estranea venga accodata o attribuita. |
| EA-04 · Aperto | **L’Elenco cambia etichetta con l’inquadratura.** In Edge massimizzato le viste 1, 2 e 3 sono state tutte chiamate «Colonne estese». Durante una prova a schermo intero l’elenco scorso è stato classificato «Gestione Fidi e Garanzie». | Provare le tre viste ferme, controllando posizione della barra e presenza del tooltip. Incrociare finestra normale, massimizzata e F11 con bordo acceso e spento. Controllare vista salvata e copertura. Ripetere sulle dimensioni native del [corpus HD](../src/training/README.md). |
| EA-05 · Riprodotto | **L’elenco scorso può impedire il completamento della pratica.** Nei giri C e D il numero PEF era coperto dalle colonne fisse. Anche dopo il dettaglio, le letture 2 e 3 restavano «Navigazione · nessuna pratica individuata» in Coda. È corretto impedire l’attribuzione senza identità certa. La vista obbligatoria «Colonne estese» restava mancante. | Provare il recupero descritto nel giro D con una riga, più righe e due pratiche dello stesso cliente. Verificare la guida e l’export a più dimensioni. Non dedurre il numero dal solo NDG o dalla vicinanza temporale. |

## Integrità dei dati e messaggi all’operatore

| ID e stato | Problema e riscontro | Verifica per chiuderlo |
|---|---|---|
| EA-11 · Bloccante | **Nota troncata accettata come completa.** Il [simulatore](../bper-emulator/site/detail.css) mostra inizialmente due righe. Nel giro D la nota in v1 conteneva 70 caratteri su 818. Il controllo dei campi obbligatori ha accettato il testo presente. A pannello espanso, v2 riporta 794 caratteri e tutte le lettere e cifre nella sequenza attesa. Restano scarti di spaziatura e punteggiatura. | Confrontare anteprima, testo espanso, nota realmente breve e nota più lunga della finestra. Verificare che una porzione visibile non passi come nota completa. Controllare anche inizio, fine, separatori, numeri e segni nel file esportato. |
| EA-09 · Corretto nei sorgenti | **Registro e Coda davano messaggi discordanti.** Nel giro C il registro ha mostrato «Estrazione completata» e `OK` anche per le letture di sola navigazione e le letture incomplete. Dopo l’arresto indicava che la coda proseguiva anche a coda vuota. | Verificare nel prossimo eseguibile che registro aperto e chiuso riportino lo stato della stessa lettura in Coda. Includere risultati tardivi, sessioni diverse e arresto con e senza lavoro residuo. |
| EA-10 · Profilo di prova | **Tooltip Fidi del profilo demo.** La vista 6 ha un popup ma il profilo dichiara `tooltipField = null`. È rimasta incompleta in finestra e in F11. Il profilo `sim-005` ha invece il campo atteso ed è stato letto. | Distinguere il caso senza valore applicabile da un campo atteso e perso. Verificare la gestione della vista facoltativa senza riempire un campo con il testo di un altro prodotto. |
| EA-12 · Verifica parziale | **Copertura effettiva del file.** In entrambe le versioni di `sim-005` mancano i due tooltip dell’Elenco e i 13 campi di Scheda Privati rispetto alla pratica intera. Il tooltip Tipo e la Scheda Privati non sono stati aperti. Il tooltip Evidenze è stato aperto ma la lettura è rimasta in navigazione. | Provare separatamente il Tipo e le Evidenze con il numero in vista. Verificare il supporto di Scheda Privati nel processo installato prima di misurare quei 13 campi. Separare i campi mai mostrati dagli errori di lettura. |

## Altri problemi da affrontare

| ID e stato | Problema e riscontro | Verifica per chiuderlo |
|---|---|---|
| EA-06 · Aperto | **Attesa alla prima lettura.** Dall’ingresso in coda al primo esito sono passati 59 s in A, 71 s in B e 85 s in C. In C il lettore segnalava 12,1 s. Con limiti temporanei ai thread sono stati osservati 26 s in D e 23 s in E. Pratica, ordine e stato delle cache differiscono. | Separare avvio del processo, caricamento dei modelli, attesa, inferenza e pubblicazione. Misurare a freddo e a caldo sulla stessa macchina. Verificare che l’operatore distingua preparazione, attesa e arresto. |
| EA-07 · Corretto nei sorgenti | **Errore al secondo avvio.** Alle 16:18:42 il log riporta `RuntimeError: wrapped C/C++ object of type QLocalSocket has been deleted` in [single_instance.py](../src/edge-agent/single_instance.py). Il dialogo operatore poteva far eliminare la connessione prima dell’ultima chiamata. Ora la chiusura precede il dialogo. La prima sessione aveva già fallito prima del rilancio. | Con il prossimo eseguibile Windows avviare due volte l’app e lasciare aperto il dialogo operatore mentre il secondo processo si chiude. Provare conferma e annullamento. Verificare una sola istanza, una richiesta operatore e nessuna eccezione. |
| EA-08 · Da verificare | **Avvisi oltre il limite di 512 token.** Osservati 727, 517 e 572 token durante i giri. [Il lettore divide la sequenza](../src/training/model.py) prima dell’inferenza. Nessuna prova che questi avvisi abbiano causato perdita di dati. La nota troncata in EA-11 corrispondeva all’anteprima visibile. | Con un esempio sintetico lungo controllare tutte le porzioni passate al modello, le parole al confine e i campi finali rispetto ai valori attesi. Distinguere il conteggio iniziale da un effettivo superamento del limite. |

## Come ripetere il collaudo

Usare l’[emulatore locale](../bper-emulator/README.md), il profilo sintetico `demo` e un archivio di prova separato. Monitor 1 da 1920 × 1200, Edge massimizzato da 1920 × 1160 oppure F11. Il client è offline, con 3 fotogrammi al secondo. Attendere la conferma di ingresso in coda prima di cambiare vista. Il profilo offre le viste 1–6, 8 e 9. «Note a Istruttoria» è fuori catalogo. «Note da Richiesta» è la vista 9.

| Prova | Sequenza e condizioni | Riscontro |
|---|---|---|
| Prima della riparazione | Avvii della cattura alle 15:51 e 16:18. | Entrambe le volte il riconoscimento era disabilitato. Nessuna lettura. |
| A · Bordo attivo | 4 → 5 → 9 → 6 → 8 → 1 → 2 → 3, poi prove di inquadratura e ritorno alla vista base. Una richiesta manuale con «Acquisisci ora». | 13 letture con esito `OK`, incluse le ripetizioni. 9 registrate sulla pratica attesa, 7 viste distinte. La vista base è stata registrata manualmente. |
| B · Bordo disattivato solo nella copia di prova | Vista 1 in finestra massimizzata, poi F11 e 1 → 2 → 3 → 4 → 5 → 6 → 8 → 9. Tutti gli scatti automatici. | 9 letture con esito `OK`, 7 registrate sulla pratica attesa. A schermo intero le tre viste dell’Elenco hanno ricevuto le tre etichette corrette. Il primo scatto massimizzato era ancora etichettato come vista 2. |

Nei primi due giri, **22 letture, 16 registrate e 6 senza registrazione**. Tutte le registrazioni riportavano il numero della pratica sintetica attesa. Il conteggio include le ripetizioni. Lo stato in Coda di quelle sei letture non è stato verificato retroattivamente.

### Ripetizione con verifica della Coda e dei file

Chrome massimizzato sullo stesso monitor. Nelle sole copie di prova, bordo disattivato e filtro titolo `Nuova PEF`. Lo stesso eseguibile riparato ha prodotto gli Excel con `--recovery-export` su un archivio sintetico dedicato. Il percorso tramite dialogo grafico non è stato provato.

| Prova | Sequenza e condizioni | Riscontro |
|---|---|---|
| C · `demo` | 1 → 2 → 3 → 4 → 5 → 6 → 8 → 9. Ripresa con F11 su 4 → 6. | 10 letture, 8 registrate, di cui 2 incomplete sulla vista 6. Le letture 2 e 3 sono rimaste in navigazione. Il tooltip era visibile nella 3, classificata come 2. |
| D · `sim-005` | Viste 1–9 automatiche al 100%. Solo per il processo di prova, `OMP_NUM_THREADS` e `MKL_NUM_THREADS` a 2. | 9 letture, 7 registrate. Tutti i tooltip Fidi e Garanzie risultavano elaborati. La 3 era classificata come 2. Restava obbligatoria la 2. |
| D · Recupero | Al 90% il numero era ancora in parte coperto. All’80% erano leggibili numero e date. Dopo lo scatto automatico della vista base, selezione di «Risultato ricerca - Colonne estese» con «Acquisisci ora», poi vista 4. | 12 letture cumulative, 10 registrate sul PEF corretto, 2 di navigazione, 0 da verificare. Excel v1 prodotto. Il pannello Nota della richiesta era compresso. |
| E · Seconda sessione | Sullo stesso archivio di D, zoom 100%, 4 → 9 con «Nota della richiesta» espansa. Altezza del testo da 32 a 199 px. Limiti ai thread a 4 solo nel processo di prova. | 2 letture su 2 associate alla pratica di D. Excel v2 prodotto con la nota estesa. |

In entrambi i file, controllati il numero PEF, i fogli «Dati Estratti» e «Versioni», i quattro gruppi di intestazioni, le 45 colonne e una sola riga. Rispetto ai [valori attesi](../bper-emulator/bper_simulator_truth.py) della pratica intera, 26 campi coincidono esattamente, 3 sono vuoti in entrambi, 15 sono assenti e 1 differisce. Le prove sono controlli funzionali del client. Non costituiscono un benchmark del modello e non giustificano una dimensione o uno zoom obbligatori.

**Totale dei cinque giri dopo la riparazione** — 46 letture, comprese le ripetizioni, 36 registrate sulla pratica sintetica attesa. Delle altre 10, 4 sono state verificate in Coda come navigazione e 6 non hanno uno stato verificato. Nessuna registrazione su una pratica diversa. La [procedura di recupero](navigazione-edge.md#se-una-lettura-non-compare-nella-pratica) è stata provata con una sola pratica sintetica per archivio.

Controllare la vista visibile prima di confrontarla con l’etichetta del client. Con «Note a Istruttoria» aperta l’indirizzo è rimasto su `#5`. Il [simulatore](../bper-emulator/site/detail.js) mantiene intenzionalmente l’ultima vista di cattura. Nella [Coda](../src/edge-agent/ui/queue_tab.py) distinguere «Navigazione · nessuna pratica individuata» da «Letta · pratica da associare» e «Lettura incompleta · da riacquisire».

## Riparazione e prove di regressione

Nell’installazione mancavano `_C_stable.pyd`, `image_stable.pyd` e cinque DLL. I sette file sono stati ripristinati dalla stessa distribuzione TorchVision 0.29.1 e verificati con gli SHA-256 del suo `RECORD`. Il programma già aperto deve uscire con **Ctrl+Q** e ripartire per ricaricarli. La X può lasciarlo nell’area di notifica.

Lo [spec di PyInstaller](../edge_agent.spec) ora raccoglie i binari di TorchVision. La [creazione dello ZIP](../tools/package_portable.py) controlla l’estensione nativa prima di sostituire l’archivio. Il [worker](../src/edge-agent/workers/capture/bper_capture_worker.py) interrompe la cattura e segnala il mancato avvio del riconoscimento. Copertura nei [test del pacchetto](../tests/test_portable_backup.py) e nei [test della cattura](../tests/test_capture_resilience.py).

Il 13 dicembre su Modal, per EA-01 e EA-02, la prova iniziale ha prodotto i tre fallimenti attesi. Dopo la correzione sono passati 233 test mirati. Nella suite rapida sono passati 2.669 test, con 28 saltati, 61 esclusi e due avvisi di deprecazione. Queste prove non sostituiscono il collaudo del prossimo ZIP su Windows.

Per EA-07 il [test del secondo avvio](../tests/test_daemon_services.py) ha confermato su Modal che la risposta arrivava ma la connessione restava aperta per tutta la durata del dialogo. Dopo la modifica sono passati 50 test di avvio e operatore, con copertura del 93% di `single_instance.py`.

Per EA-09 i tre casi del [registro](../tests/test_capture_tab.py) e della [guida](../tests/test_capture_navigation_ui.py) fallivano prima della modifica. Dopo la correzione sono passati 185 test mirati. Il registro usa l’esito di Coda per sessione e numero di cattura. L’esito tecnico dell’OCR rimane nel log diagnostico.

### Verifiche su Modal del 13 dicembre

| Codice verificato | Esecuzione | Risultato |
|---|---|---|
| Correzione del pacchetto e dell’avvio della cattura, `2755cb4` | [Suite completa](https://modal.com/apps/alfio-caprino/main/ap-E45Yz5QJOA8pSSsgwB0INk) | 2.730 superati, 28 saltati, 5 avvisi. |
| Compresa la correzione del secondo avvio, `f836628` | [Suite rapida](https://modal.com/apps/alfio-caprino/main/ap-DW3gXa6xSmnWAcqZfprTFZ) | 2.670 superati, 28 saltati, 61 esclusi, 2 avvisi. |
| Compresa la correzione dei messaggi, `6eb8f42` | [Suite rapida](https://modal.com/apps/alfio-caprino/main/ap-LAfTcU2qcU10XqEtYkJAJK) e [prove lente mirate](https://modal.com/apps/alfio-caprino/main/ap-UDXhsAZscCrod7wYyPtzo7) | 2.672 superati, 28 saltati, 61 esclusi, 2 avvisi e copertura UI del 91%. Dei 61 lenti, ripetuti i 9 relativi a replay, monitor e finestra tagliata. Passati tutti e 9, con 3 avvisi. |

Gli avvisi riguardano due variabili d’ambiente in dismissione nei test dei provider e la libreria opzionale xFormers nel replay DINOv2. Su Windows è stato provato l’eseguibile già presente sul PC con le librerie ripristinate. Le modifiche successive nei sorgenti non sono incluse in quel file.

Per il collaudo delle pratiche seguire il [piano di correzione e collaudo](piano-correzioni-ocr.md) e le [regole di attribuzione](navigazione-edge.md). Conservare qui gli esiti aggregati, senza nominativi, schermate o dati delle pratiche.
