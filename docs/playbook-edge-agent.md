# Playbook per prevenire le regressioni di Edge Agent

**Cerca il sintomo nel [registro dei problemi](problemi-edge-agent.md#priorità-di-intervento) prima di intervenire.** Chi individua una criticità apre la scheda. Chi la corregge collega la prova di regressione. Chi collauda lo ZIP registra l’esito sulla stessa scheda.

## Controlli ripetibili per la beta PEF

Per [EA-19](problemi-edge-agent.md#ea-19) ripetere la [prova sulle pagine native](../data/pef-beta/lilt-layout-v2/README.md) usando una cache OCR vuota. Confrontare `common` e `comparison.by_shape` del [riscontro di validazione](../data/pef-beta/lilt-layout-v2/val/probe-results.json). Esaminare ogni perdita indicata in `comparison.losses` prima di approvare il candidato.

1. Partire da `pef-1026-ATT-p5-1912x1012-100` con due linee e da `pef-1025-LAV-p6-2560x1440-100` con tooltip. Controllare numero, rapporto su due righe, descrizione, scadenza, importo e tipo operazione. La scadenza della seconda linea non deve diventare la data di creazione.
2. Ripetere dopo i filtri predefiniti e confrontare il [riscontro sui 37 casi](../data/pef-beta/lilt-layout-v2/val/client-fidi.json). A 2586 × 1349 verificare anche la seconda parte del rapporto. Per il tooltip della garanzia a 2560 × 1440 richiedere il numero sulla riga giusta. Se manca, tenere il testo fuori dal risultato.
3. Invertire le due linee di `pef-1003-ATT`. Verificare che F2, F3 e F10 siano letti quando compaiono per primi e che una E o una casella vuota richiedano verifica. F1 in seconda posizione non deve sostituire il numero mancante. Ripetere sul desktop remoto con lo ZIP candidato e riscontrare i valori nell'Excel.
4. Dopo ogni cambio di pesi, ripetere la verifica di `pef-1025-LAV-p7` con i [dati OCR del client](../data/pef-beta/lilt-layout-v2/val/client-inputs.jsonl.gz). A 1912 × 1012 al 90% e 2560 × 1440 al 100% il collegamento al fido manca. Anche se LiLT legge il testo atteso, il client deve lasciare vuota la descrizione estesa. A 1912 × 1012 al 100% verificare che mantenga il testo associato al fido.

Prima di confrontare due versioni del client, conservare i rapporti `heads` della versione di partenza e le impronte delle teste. Ripetere sugli stessi PNG con gli stessi ingressi. Controllare prima il riferimento 1912 × 1012, poi seguire le [priorità dei layout PEF](riconoscimento-schermo-intero.md#riconoscimento-dei-layout-pef) nell’ordine **P0** massimizzate e grandi, **P1** medie, **P2** piccole e con pannello laterale.

Usare la [verifica di conservazione](../tools/capture_preservation.py) per ogni layout. Fermare la modifica se si perde anche una sola acquisizione valida, se ne cambia il ritaglio o se compare un nuovo errore. Registrare separatamente gli errori già presenti e i falsi scatti su schermate da ignorare. Tenere distinti i risultati sul monitor intero e sulla sola finestra.

Confrontare anche Elenco con dati, vuoto e con menu aperto. Su [edge-pef-04](../data/pef-beta/panel-probe/edge-pef-04-p1.png) verificare che la denominazione troncata fermi la vista iniziale e che dopo lo scorrimento si possano acquisire la data e il dettaglio. Ripetere i [16 controlli su Elenco](../data/pef-beta/list-probe/manifest.jsonl) separatamente.

Nel [confronto delle finestre piccole](../models/pef-beta/compact/README.md#riproduzione) verificare anche la pratica `compact-pef-03` con pannello laterale. Ripetere le otto viste sul monitor intero e sulla finestra di sistema. Se la pagina proposta è corretta ma il motivo di rifiuto è `partial`, verificare la testata della pratica e i bordi. Per `compact-pef-05` confrontare Elenco prima e dopo lo scorrimento. Se la quota è sopra soglia e la classe è PEF fuori catalogo, il problema riguarda il classificatore. Separare le due cause nel verbale.

Prima di sostituire i pesi eseguire il [confronto per fotogramma](adr/0078-verifica-cattura-pef.md). Ripetere sul dispositivo MOL con la sessione remota a schermo intero e con PEF in una finestra interna. Verificare che il numero della pratica sia incluso e che la finestra vicina resti fuori. In Elenco aprire una pratica sotto una prima tabella vuota. Scorrere orizzontalmente e controllare Tipo, Stato e Fase. Se una sigla non è riconosciuta, la lettura deve restare da verificare e la sigla deve essere assente dai valori esportabili.

Iniziare a finestra massimizzata sulla postazione abituale. Ripetere l’intero percorso con una finestra libera lasciata sempre nella stessa posizione. Registrare schermo, dimensioni della finestra, scala e zoom iniziali. Contare separatamente pagine riconosciute, scatti effettivi e valori esportati. Le prove con finestre sovrapposte o tagliate verificano la sicurezza e vanno conteggiate a parte.

1. In `pef-016` aprire il testo del Tipo BMB e poi quello di Evidenze B. Ripetere sul Tipo BMS di `pef-002` e su BM di `pef-004`. Verificare che soltanto il primo passaggio valorizzi la descrizione BMB. In `pef-022` confrontare la filiale in Elenco con Filiale relazione nel Dettaglio. Esportare e rileggere i valori nelle colonne storiche.
2. In `pef-175` aprire Gestione Fidi. Con entrambe le ipoteche riferite a F1 deve mancare la vista p8. Associare G2 a F2, salvare e riaprire p8. Verificare che il testo appartenga a G1. Ripetere con F2 a confidenza maggiore in una seconda immagine e con una lettura senza identificativo. Nessuna delle due può completare F1. Controllare [consolidamento](../tests/test_practice_consolidation.py), [Excel](../tests/test_excel_export.py) e [simulatore](../tests/browser/bper_operations.cjs).
3. Eseguire i [casi geometrici](../tests/test_window_finder.py) con le cornici sfalsate in entrambi i versi, l’icona staccata dal bordo e le tabelle massimizzate. Sul pacchetto ripetere sul monitor intero e con la finestra di sistema. Una finestra coperta deve restare fuori dalla Coda. [EA-20](problemi-edge-agent.md#ea-20) riporta i risultati sui monitor sintetici.
4. Con il browser fermo passare da Fidi a **Note a Istruttoria**, quindi a **Note da Richiesta** e alla nota espansa. La scheda centrale deve restare fuori dalla Coda anche dopo una sosta. Verificare che il numero di pratica rimanga invariato, che la cattura riparta su Note da Richiesta e che il titolo della scheda inattiva non provochi scarti. Ripetere a finestra bassa. Vedere [EA-21](problemi-edge-agent.md#ea-21).

## Quando arriva una segnalazione

1. **Proteggi i dati.** Se la cattura accoda una finestra estranea o trasferisce dati tra pratiche, fermala. Se un file contiene dati errati o parziali, sospendine la consegna. Conserva l’archivio originale intatto.
2. **Apri o riapri la [scheda EA](problemi-edge-agent.md#come-aggiornare-il-registro).** Annota subito l’effetto osservato, la versione e le condizioni. Lascia la causa aperta finché non hai una prova. Una ricomparsa conserva l’ID e lo storico.
3. **Trova il primo passaggio che fallisce.** Riproduci il caso con l’[emulatore](../bper-emulator/README.md) su dati sintetici. Segui una lettura attraverso la tabella qui sotto. Cambia una condizione alla volta e conserva anche un caso valido di confronto.
4. **Scrivi il test di regressione prima della correzione.** Verifica che fallisca per il motivo osservato. Dopo la modifica ripetilo insieme al caso valido. Collega alla scheda il test, il commit e gli esiti. Se una parte richiede il desktop reale, indica quale e descrivi la prova manuale ripetibile.
5. **Aggiorna il controllo permanente.** Aggiungi al collaudo il caso che mancava e spiega nella scheda perché era sfuggito. Se cambia il recupero, aggiorna la [guida operativa](navigazione-edge.md#se-una-lettura-non-compare-nella-pratica) e il [manuale utente](manuale-utente.md). Se cambia il comportamento del client, collega la decisione negli [ADR](adr/README.md).

**Registra i progressi sulla stessa scheda EA.** Fai commit e push su `develop` per ogni passaggio verificabile, dalla riproduzione alla correzione con test e istruzioni. Collega ogni esito alla versione provata. Tieni distinti il risultato sui sorgenti, la prova con l’emulatore e il collaudo dello ZIP candidato. Se manca una prova, indica quale resta da fare.

Quando cambia la preparazione OCR, prova anche [lo scatto senza classificazione](../tests/test_bper_live_simple.py) e [l’emulatore con il worker completo](../tests/test_bper_live_harness.py). Il primo salva il PNG anche quando la pagina è sconosciuta. Il secondo segue le regole del client. Controlla in entrambi i casi che il desktop resti fuori dall’immagine. Vedi [EA-18](problemi-edge-agent.md#ea-18).

## Dove si è fermata la lettura

| Ultimo riscontro | Controllo successivo |
|---|---|
| Cattura avviata, Coda vuota | Leggi nel Registro attività se il riconoscimento si è inizializzato. Controlla monitor, finestra attiva e vista riconosciuta. I fotogrammi al secondo da soli non dimostrano che sia avvenuto uno scatto. |
| Vista riconosciuta | Cerca la riga in **Coda**. Annota sessione e progressivo. Se manca, verifica stabilità, cambio finestra e blocco della cattura prima di indagare l’OCR. |
| Etichetta diversa dalla vista mostrata | Confronta in `edge-agent.log` la [decisione visiva](adr/0071-la-testa-decide-lo-scatto.md) con `[EXTRACT] shows=` e con le [regole testuali](adr/0050-vista-gestione-fidi-letta-dal-testo.md). Se Elenco e dettaglio si contraddicono durante il cambio pagina, ripeti lo scatto. Annota programma, tema, modalità finestra, barre e pannelli. |
| Scatto in Coda | Leggi **Stato** e **Pratica**. Distingui elaborazione in corso, navigazione, pratica da associare e lettura incompleta. Confronta il Registro attività allo stesso istante. |
| Lettura attribuita | Verifica numero PEF, vista acquisita e valori in **Dati estratti**. Controlla eventuali correzioni dell’operatore e letture di altre sessioni. |
| Excel prodotto | Confronta la riga e il numero PEF nel commento alla cella NDG con la pratica attesa. Controlla anche il foglio **Versioni** e il contenuto delle celle. |

## Come verificare bordi e dettagli PEF

In `screen_monitor.decide`, `share` indica la frazione di patch del processo, `box` il riquadro stimato (sinistra, alto, destra, basso) in frazioni della finestra di sistema o del monitor, `framed` il ritaglio in pixel. `SCARTO-fuori-processo` indica assenza di una pagina ammessa, `SCARTO-inquadratura-discorde` un disaccordo fra area stimata e ritaglio. Per `SCARTO-testa-non-disponibile` controlla anche l’avviso critico di testa mancante o corrotta. In quel caso ripristina il pacchetto. Il solo log `screen_monitor.shows` confronta gli esempi con la pagina ammessa e non autorizza lo scatto.

Per [EA-04](problemi-edge-agent.md#ea-04) confronta il rettangolo e la pagina di `screen_monitor.decide` con `screen_monitor.locate` e l’eventuale `screen_monitor.detail`. Ripeti con il monitor intero, finestra libera, affiancata, massimizzata e pannello laterale. Affianca la pagina a metà e a un terzo del monitor, accanto a un’altra finestra dello stesso programma e di un altro. Prova Soggetti, Fidi e Note sia al 100% sia con zoom elevato. Controlla che la finestra coperta o trascinata fuori resti bloccata, come pure la testa assente o discordante. Confronta separatamente le 16 pagine ammesse e gli 84 scarti del [lotto multiapplicativo (serie v2)](../data/desktop-multiapp/README.md). Registra il controllo sullo ZIP Windows separatamente.

## Collaudo del pacchetto Windows

Su una postazione di prova autorizzata, identifica lo ZIP per versione, commit e SHA-256. Estrailo in una cartella vuota. Usa i modelli inclusi, senza percorsi esterni o librerie aggiunte a mano. Riserva al processo di prova due cartelle distinte per `EDGE_AGENT_RECOVERY_DIR` e `EDGE_AGENT_BACKUP_DIR`. Usa un operatore di prova. Una nuova sessione può ereditare dati della stessa pratica da altre sessioni dello stesso archivio.

Inizia con un archivio vuoto per ogni scenario indipendente. Riutilizzalo solo per le prove di ripresa e continuità. Annota monitor, dimensioni effettive della finestra, browser, zoom, bordo e filtro titolo. Tieni visibili soltanto contenuti sintetici.

Avvia l’[emulatore locale](../bper-emulator/README.md). Con `sim-005` percorri le nove viste PEF in ordine. Attendi lo scatto in Coda prima di cambiare vista. Se manca, annotalo prima di usare **Acquisisci ora**. Un recupero manuale riuscito lascia aperto il difetto della cattura automatica. Registra separatamente l’esito di ciascuna prova collegata.

| Prova | Condizioni da ripetere | Quando fermarsi o riaprire la scheda |
|---|---|---|
| **1. Avvio** · [EA-01](problemi-edge-agent.md#ea-01) · [EA-02](problemi-edge-agent.md#ea-02) · [EA-07](problemi-edge-agent.md#ea-07) | Apri il [dettaglio sintetico](http://127.0.0.1:8765/?practice=sim-005#4). Verifica la prima registrazione e il rilancio. Prova il riconoscimento indisponibile solo su una copia di prova separata. | Nessuna lettura sulla copia integra, avvio silenzioso senza riconoscimento, doppia istanza o eccezione al rilancio. |
| **2. Finestra e vista** · [EA-03](problemi-edge-agent.md#ea-03) · [EA-04](problemi-edge-agent.md#ea-04) | Alterna finestre estranee e viste 1, 2, 3. Controlla ciò che vedi, inclusi scorrimento e tooltip. Ripeti a dimensioni native diverse, in finestra normale, massimizzata e F11, con tema chiaro e scuro, e con un pannello laterale aperto nel programma che ospita la pagina. | Immagine estranea in Coda, etichetta salvata diversa dalla vista mostrata o lettura dell’Elenco chiamata «Gestione Fidi». |
| **3. Identità e messaggi** · [EA-05](problemi-edge-agent.md#ea-05) · [EA-09](problemi-edge-agent.md#ea-09) | Mostra il numero coperto, poi leggibile, e apri il dettaglio. Ripeti il [cambio A → B → A](piano-correzioni-ocr.md#3-collaudo-ancora-da-eseguire-sul-campo) con due pratiche dello stesso cliente e risultati tardivi. | Attribuzione incerta accettata, vista valida mancante dopo il recupero, messaggio di successo incompatibile con la Coda o dati di B in A. |
| **4. Tempi e testi lunghi** · [EA-06](problemi-edge-agent.md#ea-06) · [EA-08](problemi-edge-agent.md#ea-08) | Misura il tempo dall’ingresso in coda alla pubblicazione a freddo e a caldo. Confronta le parole al confine tra due porzioni di testo interamente visibile. | Attesa anomala ripetibile a parità di condizioni, stato ingannevole, parole perse o duplicate. |
| **5. Contenuto del file** · [EA-10](problemi-edge-agent.md#ea-10) · [EA-11](problemi-edge-agent.md#ea-11) · [EA-12](problemi-edge-agent.md#ea-12) · [EA-13](problemi-edge-agent.md#ea-13) · [EA-14](problemi-edge-agent.md#ea-14) | Confronta `demo` e `sim-005`. Prova i tooltip e le [varianti della nota](#come-collaudare-la-nota). Verifica sia **Esporta pratica** sia [l’export di recupero](recupero-sessioni.md) sullo stesso caso. | Nota troncata accettata, testo alterato, campo preso da un altro prodotto, valore atteso perso o esito diverso fra i due percorsi. |

## Come collaudare la nota

**Parti dal sintomo osservato sulla stessa pratica.** Un campo vuoto può avere cause diverse. Controlla prima lo stato in Coda, poi il risultato di quello scatto. La riga consolidata può mostrare ancora una nota valida precedente.

| Osservazione | Prova da ripetere | Scheda |
|---|---|---|
| Anteprima chiusa o ultima riga fuori finestra | Espandi il pannello e ripeti nella stessa sessione. Controlla che la lettura parziale sia sostituita. | [EA-11](problemi-edge-agent.md#ea-11) |
| Riquadro intero e avviso «Nota · verifica cifre e segni» | Segui la [procedura dell’operatore](manuale-utente.md#doppia-lettura-della-nota). Verifica il blocco e il recupero in [entrambi gli export](#se-la-coda-chiede-di-verificare-cifre-e-segni). | [EA-14](problemi-edge-agent.md#ea-14) |
| Nota presente senza avvisi ma testo diverso dal riferimento | Individua [dove cambia il carattere](#se-cambia-una-lettera-o-una-cifra). Conta separatamente cifre, segni e testo intero. | [EA-14](problemi-edge-agent.md#ea-14) |
| Riquadro intero ma nota assente | Controlla prima il titolo. Se mancano righe nelle finestre larghe, [ripeti a dimensioni native diverse](#se-la-nota-sparisce-in-una-finestra-larga). | [EA-15](problemi-edge-agent.md#ea-15) · [EA-16](problemi-edge-agent.md#ea-16) |

### Prova di visibilità e completezza

1. **Isola il blocco.** Completa prima le altre viste obbligatorie. In [vista 9](http://127.0.0.1:8765/?practice=sim-005#9) verifica che il numero PEF nella testata sia intero. Se manca «Colonne estese» o il dettaglio resta senza attribuzione, l’export può fermarsi per un altro motivo. Evita esclusioni, accettazioni e correzioni manuali.
2. **Prova un testo parziale.** Acquisisci l’anteprima di `sim-005` con e senza barra di scorrimento. Ripeti con il pannello aperto e l’ultima riga fuori finestra. Per ogni prova verifica che la lettura risulti incompleta e che nessuno dei due export crei il file.
3. **Prova il recupero.** Riapri la stessa sessione. Mostra titolo, autore, corpo e bordo inferiore. Espandi e acquisisci di nuovo. La prima lettura deve risultare sostituita. Verifica la nuova cella dopo entrambi gli export.
4. **Prova le note brevi.** Nell’emulatore di prova varia solo il testo sintetico di `#pd-request-note`. Usa un campo vuoto, una riga, due e tre righe. Lascia vuoto il primo caso. Una riga deve passare anche a pannello chiuso. Con due righe chiuse la guida deve chiedere l’espansione. A pannello aperto devono comparire tutte le righe, senza titolo, autore o pulsanti.
5. **Verifica il testo.** Confronta la cella con il testo originale del simulatore e con **Dati estratti**. Verifica inizio, fine, cifre, segni, separatori, lettere e accenti. Ripeti alle [dimensioni di controllo](problemi-edge-agent.md#prova-delle-note-sul-simulatore) e a [densità diverse](problemi-edge-agent.md#ea-15). Se il corpo è visibile ma il campo è vuoto, controlla anche come l’OCR legge il titolo.

### Se cambia una lettera o una cifra

1. **Riproduci [EA-14](problemi-edge-agent.md#dove-cambiano-i-caratteri).** Usa la vista 9 espansa di `sim-005` e la variante di tre righe «Prima riga», «Seconda riga.», «Terza riga.». Parti da 1912 × 1012 e ripeti a 1920 × 1060, 1280 × 897, 1366 × 650 e 2560 × 1160. Confronta il testo visualizzato riga per riga. Separa le differenze di spaziatura.
2. **Individua il primo errore.** Su dati sintetici, confronta il ritaglio, i codici di `rec_latin.onnx`, il testo decodificato, il campo LiLT e la cella Excel. Se il codice della lettera manca già tra le predizioni, una soglia sulla confidenza media della riga non permette di ricostruirla.
3. **Varia un fattore per volta.** Ripeti prima con lo stesso input e la stessa larghezza di riempimento. A parità di modello e dimensioni, sposta il ritaglio di un pixel in alto o in basso. A ritaglio invariato prova separatamente senza nitidezza aggiuntiva e senza regolazione del contrasto. Conta sia le righe recuperate sia quelle prima corrette che peggiorano.
4. **Confronta i lettori.** Sul [corpus HD versionato](../src/training/README.md) riproduci prima il controllo a 1912 × 1012. Usa gli stessi riquadri per tutti i riconoscitori, poi confronta [margini di zero, uno e due pixel](confronto-ocr-note.md#margini-e-finestre-larghe). Separa le note complete dai campi vuoti, assenti o parziali. Conta una nota una volta per schermata. Riporta anche il numero di pratiche distinte.
5. **Verifica le cifre.** Per ogni dimensione confronta la sequenza di cifre e, separatamente, segni e separatori. Distingui il campo vuoto da un valore presente e sbagliato. Controlla il numero nel suo contesto originale fino alla cella Excel. Una sequenza di cifre identica può nascondere una virgola spostata. Conserva solo conteggi, versione e condizioni di prova.

### Se la Coda chiede di verificare cifre e segni

1. **Ripeti le due discordanze sul corpus.** Nella [prova con due sorgenti](confronto-ocr-note.md#prova-esplorativa-con-rilevamento-comune) Nano perde una cifra a 1912 × 1012 sui pixel preparati. A 2845 × 1966 la sequenza ha una cifra in più sui pixel originali. Verifica prima il controllo, poi l’altra finestra. Controlla il testo restituito dal lettore completo, dopo il passaggio nell’archivio.
2. **Controlla il rifiuto.** Con la pratica attribuita e le altre viste complete, verifica che quello scatto lasci vuota la nota e compaia in **Coda → Mostra solo da verificare**. La guida deve indicare come riacquisire. La singola lettura non deve offrire accettazione o esclusione. Prova entrambi gli export, anche dopo la riapertura. Non deve apparire alcun file.
3. **Prova il recupero.** Verifica che il blocco resti con una nota di un’altra pratica, con la stessa pratica in una nuova sessione o dopo una correzione manuale. Torna nella sessione e nella revisione del processo originali. [Riacquisisci la nota intera](navigazione-edge.md#se-la-coda-indica-nota--verifica-cifre-e-segni) con uno zoom diverso. Controlla la sostituzione in Coda e confronta la cella in entrambi gli Excel con il valore atteso, comprese le correzioni confermate.
4. **Cerca gli errori a cifre uguali.** I [test con letture discordanti](../tests/test_offline_extraction.py) includono `12,50` e `1250`, `-12` e `12`, `12%` e `12`, `1 23` e `12 3`. Verifica anche le note senza avvisi sul riferimento. Due letture identiche possono avere lo stesso errore.
5. **Conta gli scatti da ripetere.** Nella [prova su 290 schermate](confronto-ocr-note.md#verifica-del-client-con-doppia-lettura) la protezione ha bloccato 13 note. In dieci casi i gruppi numerici letti sui pixel originali erano giusti. In tre di questi anche l’intero testo coincideva a spazi rimossi. Misura sia gli errori sfuggiti sia i nuovi scatti richiesti.

### Se la nota sparisce in una finestra larga

1. **Ripeti [EA-16](problemi-edge-agent.md#ea-16).** Confronta le stesse pratiche a 1912 × 1012 e a 3840 × 2025, poi le finestre casuali. Registra le dimensioni della pagina, del fotogramma preparato e dell’immagine che arriva al rilevatore.
2. **Individua la perdita.** Verifica in ordine il riconoscimento di PEF, il titolo della nota, il numero di riquadri nel corpo e il campo restituito. Esamina anche i campi presenti con righe mancanti. Evita di accettare la nota in base al solo riconoscimento di PEF.
3. **Isola il ridimensionamento.** Nel collaudo ripeti a parità di fotogramma e pesi, variando soltanto il lato massimo di RapidOCR da 2000 a 4096 pixel. Verifica anche le finestre piccole e il controllo. Controlla la qualità delle cifre oltre al recupero del testo, la memoria e i tempi.
4. **Controlla il ritorno alla scala iniziale.** Con lo stesso processo leggi una nota a 1912 × 1012, una a 3840 × 2025, un’altra vista e di nuovo il controllo. Solo le Note con larghezza nativa da 2800 pixel usano il limite di 4096. Se una riga manca già nei riquadri, la seconda lettura non può recuperarla.

## Come registrare il risultato

Aggiungi alla cronologia della scheda una riga per versione provata. Se più schede condividono una prova, registra i dati comuni una sola volta nel registro e collega le singole schede. La riga di esempio riprende i [giri D ed E](problemi-edge-agent.md#ripetizione-con-verifica-della-coda-e-dei-file).

| Data e versione | ID e scenario | Atteso e osservato | Esito e prova | Rischio residuo |
|---|---|---|---|---|
| 13/12/2026 · copia riparata, base `ce961d4` | EA-11 · `sim-005`, anteprima | Attesa una segnalazione di incompletezza. Ottenuto un file con 70 caratteri su 818. | Fallito nel giro D | In E l’espansione ha recuperato il contenuto alfanumerico. Restano scarti di punteggiatura e spazi. |

- **Per le acquisizioni**, separa scatti in coda, letture registrate, viste distinte, navigazione, scarti ed esiti non verificati. Distingui gli scatti automatici dai recuperi manuali.
- **Per l’Excel**, confronta le 45 colonne con «Scarica verità pratica» dell’emulatore. Conta separatamente coincidenze, vuoti attesi, valori diversi e assenti. Spiega gli assenti in base alla vista effettivamente mostrata e all’attribuzione.
- **Per il rilascio**, indica per ciascun caso se la prova è superata, fallita o non eseguita, con la motivazione. Finché un P0 fallisce o manca la verifica sullo ZIP candidato, la raccomandazione resta di sospendere la distribuzione. Ripeti la prova su ogni nuovo pacchetto anche dopo la chiusura della scheda.

## Perimetro delle prove Qt del 2 dicembre 2026

Su Modal, con Qt offscreen e `tools/modal_tests.py`, gli 11 moduli su tray, daemon, resilienza e interfaccia hanno superato 118 prove su 118 in 10,62 s. La suite veloce completa ne ha superate 1.557. Questo precedente lascia da verificare su Windows il rendering delle notifiche, il lampeggio della barra e il recupero da Win+L della versione da consegnare.
