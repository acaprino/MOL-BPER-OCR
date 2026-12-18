# Analisi e data entry delle pratiche BPER

Questa guida segue una pratica dall’incarico al completamento del data entry, all’inoltro, alla sospensione o alla restituzione. Il riciclo e l’abbandono sono esiti alternativi motivati. Il riesame parte dallo stato già trovato. La delibera, la prestipula, la gestione delle scadenze successive e l’esito creditizio restano fuori perimetro.

[Percorso ordinario](#percorso-ordinario) · [Chiusura](#ripetere-la-chiusura) · [Eccezioni e ripresa](#eccezioni-rientro-e-condizioni-di-arresto) · [Punti aperti](#verifica-delle-fonti-e-punti-aperti) · [Confronto con le registrazioni](#confronto-con-le-registrazioni) · [Confronto locale](#rigenerare-e-navigare-il-confronto-locale)

**Beta PEF** · Per le pratiche già note, dalla ricerca a Note da Richiesta, usare la [verifica interna delle fonti](../data/processo-mutui/README.md#verifica-interna-della-beta-pef). I [24 casi](../data/processo-mutui/casi-pef-beta.csv) e i [32 campi](../data/processo-mutui/riscontri-pef-beta.csv) consentono di iniziare le prove senza chiedere altre registrazioni. La [matrice interna](../data/processo-mutui/matrice-lacune.csv) conserva i punti aperti sulle tipologie, sul flusso completo e sugli altri applicativi.

Per gli approfondimenti successivi usare il [questionario per MOL](Mutui-BPER-evidenze-e-questionario-MOL.docx). In M02 e M03 annotare separatamente lo stato e la fase PEF, il macrostato e lo stato Q-Task. In M08 riportare la decisione sui dodici casi di anomalia.

## Dal grafo operativo alla mappa dell’operatore

Per leggere i [due grafi della stessa pratica](navigazione-edge.md#i-due-grafi-della-pratica) affiancare il percorso sintetico alle singole operazioni. Il programma distingue, per esempio, **Visualizza pratica** e **Avvia lavorazione**. Entrambe portano da Risultato ricerca a Elenco Soggetti. Solo la seconda può cambiare lo stato nell’esercitazione. Dalla freccia che unisce le due tappe nella Mappa non si può dedurre quale comando sia stato eseguito. Per confermare l’effetto occorre rileggere lo stato PEF.

Nel [registro completo](../data/processo-mutui/registro.html) cercare prima `Visualizza pratica` e poi `Avvia lavorazione` nella scheda **Archi**. Per le righe con partenza **Menu della riga**, confrontare le colonne **Condizione**, **PEF** e **Q-Task**. Nella [guida della beta](navigazione-edge.md#dalla-singola-vista-alla-tappa) individuare le viste che il client può effettivamente acquisire nelle due tappe.

## Usare il simulatore e verificare un passaggio

Dalla radice del progetto avviare `python bper-emulator/serve_bper_simulator.py`. Aprire [Ricerca incarichi](http://127.0.0.1:8765/?percorso=qsearch&caso=mutui-005&guida=1). Con **F4** aprire la guida, leggere separatamente PEF e Q-Task e usare le azioni disponibili. **Esc** chiude la guida o torna alla vista precedente. Il selettore di pagina serve alla consultazione. La conferma di un’operazione passa per l’azione corrispondente. **Registro degli stati** mostra gli ultimi 20 passaggi del caso.

La guida permette di cercare i [366 casi sintetici](../bper-emulator/README.md#catalogo-dei-366-esercizi). Il selettore **Variante di esercitazione** propone a parte quattro scenari di verifica. Ogni variante mantiene le proprie modifiche. Aprire il [registro operativo](../data/processo-mutui/registro.html) dalla copia locale per consultare i riscontri anche senza avviare il simulatore.

Per riprodurre le due pagine autonome, usare i comandi seguenti. I video rimangono nella copia locale del repository.

```bash
python -m tools.registro_data_entry --out outputs/Registro-BPER.html
python bper-emulator/serve_bper_simulator.py --export outputs/Simulatore-BPER.html
```

Aprire **Registro-BPER.html**, scegliere una scheda e filtrare anche per più parole. Per esempio, cercare `da_04` in **Campi**, `viewer editall` in **Cambi** e `V07 00:49:06` in **Archi**. Ogni scheda consente di scaricare il CSV filtrato. In **Simulatore-BPER.html** premere F3 dal catalogo per entrare nel percorso mutui.

| Scheda | Domanda a cui risponde |
|---|---|
| Passi | Quale applicativo e pagina aprire, con quali prerequisiti, campi, azioni, ritorni e recuperi? Include 80 viste operative o di supporto, 2 viste di riesame e 15 successive. |
| Archi | Da quale vista si parte, dove si arriva, a quale condizione e con quale effetto su PEF, Q-Task o sui soli dati locali? «Invariato» significa mantenere l’ultimo stato noto, anche se vuoto. |
| Campi e Controlli | Qual è la fonte da confrontare, quale la destinazione e quando si applica il requisito? Le 269 chiavi di dominio sono separate dai 22 controlli locali. |
| Trasferimenti, Eccezioni e Gesti | Quali condizioni e azioni riferisce il catalogo delle sessioni? Sono 295 descrizioni di trasferimenti, 273 condizioni e 520 gesti. Possono ripetersi fra casi o descrivere azioni solo riferite a voce. |
| PEF e Q-Task | Quali letture dello stesso caso si possono dimostrare per ciascun sistema? Si usano identificativi C01–C23, mai i nomi per collegare le pratiche. |
| Esercizi e Varianti | Quale caso usare, con quali stati iniziali e quale esito atteso? La somiglianza con un video riguarda lo scenario. |
| Riletture | Quali fotogrammi mostrano veramente lo stato? I 22 punti comprendono 18 testate, due destinazioni selezionate e due fotogrammi dell’avvertenza PEF. |
| Video, Intervalli, Cambi e Senza analogo | Quali sono file, impronta, pratica, confini temporali, titolo originale, vista proposta e criterio? Gli intervalli sono relativi al singolo MP4, con estremo finale escluso. I cambi ordinano due segmenti contigui, senza attribuire al gesto una causa certa. |

## Percorso ordinario

Gli identificatori fra apici sono nodi di [grafo.json](../data/processo-mutui/grafo.json). Le finestre temporali sono esempi verificabili. Quando gli estremi sono due letture distinte, il gesto esatto può essere avvenuto in un punto intermedio. A ogni consultazione mantenere i due stati correnti, salvo gli effetti espliciti in tabella.

| Ingresso → uscita | Azione, dati e destinazione | Se qualcosa manca | Riscontro |
|---|---|---|---|
| Q-Task · `qsearch → qlist → qcase` | Cercare l’incarico per ID o chiave cliente. Incrociare pratica PEF, NDG, stato, area e operatore con la riga. Aprire la scheda corretta. | Se la lista è vuota rivedere i filtri. Includere gli archiviati nel riesame. Per Compilazione, Attesa o Archiviata consultare storico e documenti. | V01 00:00:29.312–00:00:59.312, V05 00:03:24–00:06:06.438 |
| BSpace e PEF 3.0 · `portal → home → search → p1` | Cercare per numero PEF o NDG dell’incarico. Leggere entrambe le tabelle, colonna Evidenze, tipo, stato, fase, assegnatario e fumetto. Distinguere il canale BMB con BM da BMM. | Correggere il criterio se non ci sono risultati. Se un dato identifica un altro soggetto, fermarsi e riaprire l’incarico. Home e lista vuota sono ricostruite. | V02 00:00:24–00:00:34.250, V01 00:01:13.125–00:01:36.875 |
| PEF 3.0 · `menu → loading → p4` | In una pratica lavorabile scegliere Avvia lavorazione. Verificare in elenco ATT → LAV a fase IST invariata. Visualizza mantiene i codici. | PDCGPC0002A richiede una scelta. Annullare o confermare. In caso di errore di accesso chiudere la scheda, ripetere la ricerca e controllare il lock. | V08 00:00:46.625 e 00:16:58.312, avvisi 00:13:16 e 00:15:54, V06 00:38:39 |
| PEF 2.0 · `p4 ↔ alerts` | Verificare ruolo, NDG, garanti, coobbligati e fondo. In VEP prendere visione delle segnalazioni di ogni soggetto. Il ritorno in lavorazione può portare a IST nell’esercitazione. | Se manca la presa visione, scegliere il soggetto ancora da verificare. In sola lettura conservare la fase. | V01 00:02:06–00:03:48, V11 00:02:24–00:02:32 |
| PEF 2.0 · `p5 ↔ p6/p7/p8 ↔ p9 ↔ note_open` | Confrontare importo, scadenza, codice e descrizione estesa del fido con la linea di garanzia, il garante e l’ipoteca. Dalla nota rilevare FICS, proposta, durata e finalità. | Cercare la garanzia anche nelle righe successive. Se Fidi è bloccato rileggere il motivo. Una linea non visibile resta da verificare. | V05 00:06:48–00:06:54, V07 00:04:19–00:05:13, V01 00:06:24–00:08:48 |
| DeskWorkflow e PriceLab · `offers → price → print` | Usare il numero di proposta, confrontare data, prodotto, importo, durata, tasso, spese e condizioni con nota e documenti. Riportare la proposta in `da_23`. | Rivedere proposta e listino se discordanti. Lo stato commerciale non aggiorna PEF né Q-Task. | V01 00:09:36–00:12:48, V05 00:23:54 |
| Gestione documentale · `documents ↔ viewer` | Filtrare per soggetto, fido e garanzia. Confrontare identità, redditi, domanda, visura, perizia, preventivo, CaReN e relativi allegati. Ripetere per ogni intestatario e immobile. | Tornare all’elenco, controllare altre categorie e date, riaprire il PDF. Usare **Verifica data entry** per segnalare l’assenza o una discordanza. | V01 00:16:42–00:19:33, V03 00:28:06–00:28:54 |
| Q-Task · `people → person → contacts → people`, `qcase ↔ property` | Riportare ruolo e chiave da PEF, anagrafica e recapiti dai documenti, Comune, indirizzo, foglio, particella, subalterno e valore da visura e perizia. Controllare le righe salvate. | Correggere obbligatori e data di nascita. Mantenere separati i record, riaprire quello interessato. Per il produttore confermare la corrispondenza tra mandato, codice e ragione sociale. | V01 00:15:49–00:15:54 e 00:27:49–00:29:24, V04 00:28:22 |
| Q-Task · `data ↔ editall` o sezioni | Compilare finanziamento e condizioni, redditi, coperture e note. Per CONSAP verificare linea e quota. Per SAL distinguere prezzo, lavori, stima attuale e finale. Per surroga verificare contratto e iscrizione originari. | Tornare a PDF, nota, listino o foglio senza salvare. Correggere, salvare e riesportare. Il report usa i dati salvati. | V03 00:04:50 e 00:16:13, V08 00:29:24, V10 00:41:08–00:44:18 |
| Q-Task · `notes → data → qnotes → noteform → qnotes` | Copiare `no_01` nella nuova nota dello stesso incarico, tipo Note Arad o Nota Anal. Verificare la riga nello storico. | Se il testo è vuoto, contiene caratteri rifiutati o diverge dalla versione corrente, correggerlo e ricontrollare il tipo. | V01 00:42:11–00:42:19, V08 00:03:18–00:03:40 |
| Report Server e Documenti Q-Task · `reports → matrix → qdocs → upload → qdocs` | Usare IdIncarico, verificare matrice, esportare Excel e imbarcare il file in Pratica / Altro doc richiedenti. Verificare la riga inserita. | Evitare file di altri incarichi, scaduti o incompleti. Dopo un salvataggio riesportare e imbarcare l’ultima versione. | V01 00:42:27–00:43:21, V02 00:33:11–00:33:27, V07 00:48:11–00:48:27 |
| Verifica locale · `review → complete` | Confrontare `da_04` col fido, `da_05` con la durata della nota, `da_23` con PriceLab e `rd_01` con l’NDG del primo richiedente. Completare il data entry con nota e matrice attuali. | Bozze, anomalie aperte, differenze o restituzione pendente bloccano la chiusura. Riaprire la fonte e correggere la sezione segnalata. | Pannello di esercitazione senza schermata bancaria attestata |
| Q-Task · `check → compile` | Scegliere Istruttoria e Compilazione PEF. Impostare CONSAP o VOUCHER quando previsto dal caso, altrimenti lasciare vuoto. Eseguire la transizione una volta e rileggere testata e storico. Solo Q-Task avanza. | L’inoltro ripete i controlli anche se si entra direttamente in Workflow. In caso di rifiuto correggere la causa indicata. | V01 00:43:41.250–00:43:47.125, V07 00:48:49–00:49:06, V11 00:32:27.625–00:32:39.125 |

### Ripetere la chiusura

1. Con il [simulatore avviato](../bper-emulator/README.md#percorso-multiapplicativo-dei-mutui), aprire [Ricerca incarichi per mutui-001](http://127.0.0.1:8765/?percorso=qsearch&caso=mutui-001). Premere **Cerca** e aprire la riga trovata. **F3** o **F4** apre la guida. In FICS usare **F4** perché **F3** riporta al menu.
2. Verificare Persone, immobile, PEF e allegati. In **Dati aggiuntivi → Modifica** aggiornare i dati, copiare il testo della **Nota Checklister** e salvare. Nello storico dell’incarico usare **Note → Inserisci**, scegliere **Note Arad** o **Nota Anal**, incollare e salvare.
3. Verificare **IdIncarico** in **Report Server** e scegliere **View Report → Excel**. Controllare la matrice. In **Documenti → Imbarca** selezionare **Pratica**, **Altro doc richiedenti** e il file `.xlsx` appena esportato. Lasciare disattivati **Incompleto** e **Scaduto**. Salvare e verificare la riga.
4. Per fermarsi prima dell’inoltro scegliere **Verifica data entry → Completa data entry**. Per inoltrare, in **Workflow** selezionare **Istruttoria / Compilazione PEF** e l’attributo previsto (CONSAP, VOUCHER o vuoto). Premere **Esegui transizione** e verificare testata e storico. Lo stato PEF va letto separatamente.
5. Con **Ripristina caso** ripetere la prova senza allegato, con un foglio diverso o dopo un nuovo salvataggio dei dati. Dopo ogni salvataggio riesportare e imbarcare la matrice aggiornata. Il CSV serve alla consultazione.

La corrispondenza esatta della nota, il confronto binario dell’Excel, le formule e i messaggi di blocco sono regole dell’esercitazione. Gli importi e il rapporto rata/reddito sono esempi didattici. Le prime 48 chiavi del catalogo identificano il lotto storico delle catture.

## Eccezioni, rientro e condizioni di arresto

In **Verifica data entry** scegliere il problema, specificare fonte e motivazione e scegliere **Registra anomalia**. Il pannello `pending` propone il ramo previsto per il canale. La registrazione blocca l’inoltro. Se il fascicolo del catalogo è incompleto, il simulatore blocca anche il completamento locale. L’esercizio SAL `mutui-003` consente di procedere annotando la carenza. La sola risoluzione di una segnalazione non aggiunge il documento al fascicolo. Si può tornare alla verifica prima della decisione.

| Condizione | Ramo nel simulatore | PEF dopo la conferma | Q-Task dopo la conferma | Fondamento |
|---|---|---|---|---|
| BMB, evidenza B o BP, documento mancante o chiarimento | `recycle` con nota di integrazione | Codici conservati | Checklist | V01, V11 e regola descritta in V06 00:08:39–00:11:08. L’esempio sintetico usa B. |
| BMB con BM, documento obbligatorio mancante | `abandon` con motivo | ABB, fase conservata | Checklist | V04 00:30:57–00:33:07, V06 00:08:39–00:11:08. Il caso `mutui-bm-check` è sintetico. |
| BMB con BM, chiarimento minore | `recycle` | Codici conservati | Checklist | V04 ammette anche la sospensione. Per ripetibilità qui si propone il riciclo. |
| BMB, errore non modificabile su fido o garanzia | `abandon` con motivo | ABB, fase conservata | Checklist | V05 00:06:06–00:12:33 e spiegazione in V06. Il percorso di conferma è simulato. |
| BMS o BMM, documento mancante o integrazione minore | `suspend` con motivo | SOS, fase conservata | Checklist | Stato SOS visibile in V05 00:46:46.875. Comando, motivazione e conferma sono ricostruiti. |
| Fonte incerta o discordanza irrisolta, oppure errore strutturale BMS/BMM senza regola certa | `return_case` con motivazione | Codici conservati | Checklist, inoltro bloccato | **Ipotesi locale**. Nessuna prova diretta di codice, destinatario, termine o presa in carico della restituzione. |
| Integrazione ottenuta | Riaprire `review`, documentare il riscontro, passare a `resolved` e rettificare i dati | Nessun cambio automatico | Resta lo stato corrente | Recupero simulato. La nota aggiornata va ricopiata e la matrice rigenerata. Il riscontro scritto da solo non sana un valore discordante. |

La chiusura del data entry, l’esito motivato e l’inoltro sono punti di arresto distinti. Dopo riciclo, sospensione o abbandono l’eventuale consegna Q-Task richiede una nuova operazione esplicita, con nota, matrice e controlli aggiornati. Nessun automatismo a due giorni. Il termine riferito nel parlato riguarda un’attività successiva. L’uscita tecnica PEF apre l’avvertenza, consente di annullare oppure conduce al logout. Chiudere la linguetta con la X. L’uscita conserva i codici.

**Riesami da ripetere.** `mutui-att-review` conserva ATT / IST con Q-Task già in Compilazione e Fidi non accessibili, come nei riesami V06 00:21:15–00:37:35. `mutui-abb-review` conserva ABB / IST con Q-Task in Attesa delibera, come in V06 00:11:12–00:15:51. `mutui-008` presenta un incarico archiviato. `mutui-pef-only` riproduce il limite di V12 senza inventare un incarico Q-Task. Le combinazioni sono esempi, indipendenti dai dati identificativi delle registrazioni.

**Ritorni e bozze.** Le modifiche ai campi delle schede dati e al testo della nota sono conservate in memoria per pratica e, dove previsto, per persona o immobile. Cambiare finestra o caso e tornare conserva la bozza. Salva la applica, Annulla la scarta. Ripristina caso azzera il solo caso corrente. Ricaricare la pagina azzera la sessione. File selezionati prima dell’imbarco, zoom, filtri e posizione di scorrimento possono richiedere una nuova selezione al cambio di pagina.

## Verifica delle fonti e punti aperti

- Le [12 registrazioni](../data/recordings-index/video.csv) durano 07:27:59,595. La scansione verifica SHA-256, continuità dell’indice e decodifica di 432.568 fotogrammi nativi. La differenza rispetto ai 430.078 record indicizzati dipende da V12, con 5.335 fotogrammi nativi a 30 fps e 2.845 posizioni indicizzate a circa 16 fps. Per V12 l’estremo finale degli intervalli è escluso. Il confronto visivo è automatico con riletture mirate a risoluzione originale. Per il parlato è stato usato il [catalogo multimodale](../data/recordings-index/catalogo-unificato.json) già disponibile. Non è stato eseguito un nuovo ascolto integrale.
- Per i nove incarichi nuovi si distinguono le testate Q-Task prima e dopo l’inoltro in V01–V04 e V07–V11. In **V07 / C19** l’ultima lettura OCR di Checklist alle 00:48:42.938 precede le due testate verificate a 00:48:49.000 e 00:49:06.000. A 00:48:56.000 la destinazione è già selezionata, mentre lo storico riporta ancora Checklist. La seconda testata mostra Istruttoria / Compilazione PEF. V05 e V06 documentano 14 riesami, oltre alla ricerca finale di V05. V12 riguarda PEF.
- In **V10 / C22** il segmento 00:44:29.312–00:44:31.000 era indicizzato come «Modale Avviso Sospendi». A 00:44:29.500 e 00:44:30.500 l’avvertenza PDCGPC0012A chiede «Uscire dalla pratica?». La nota può parlare di sospensione. Il codice PEF finale resta da verificare. Q-Task mostra Checklist a 00:45:18.500, la destinazione selezionata a 00:45:22.500 e Compilazione PEF in testata a 00:45:28.625. Il registro conserva l’etichetta originale e la rettifica. Le [riletture](../data/recordings-index/riletture.csv) distinguono la selezione dalla conferma in testata. In V05 si legge SOS su un’altra pratica.
- Sui 4.478 intervalli, incluse 637 microtransizioni, si propongono 4.347 analoghi dal titolo, 5 dal candidato unico e uno dalla rilettura di V10. **125 intervalli senza analogo** comprendono 47 desktop o Teams, 35 PEF 2.0, 21 Q-Task, 17 documentali, 3 Nuova PEF, un browser e uno ignoto. La scelta della vista precede la misura. Il titolo da solo non certifica la corrispondenza dei dati, dei controlli, del documento o della posizione di scorrimento. Tra le viste senza analogo ricorrono schermate miste e passaggi rapidi.
- Dei 1.450 abbinamenti al lettore PEF, 155 riguardano CaReN, 72 la visura, 42 il preventivo e 32 il rapporto rata/reddito. Il titolo permette di abbinare altri 184 intervalli a una famiglia di documenti. **965 restano generici**, rispetto ai 1.149 della revisione `6ba3eb9`. In questi casi il confronto riguarda cornice, strumenti e ingombri. Il facsimile Redditi PF è un analogo per il controllo dei redditi anche quando il titolo cita il 730. La corrispondenza del modulo fiscale è da verificare. Le schermate contengono valori sintetici. Il valore ISEE mancante resta da verificare.
- La classificazione degli intervalli senza analogo distingue 47 schermate esterne, 37 uscite o avvisi da scomporre, 21 caricamenti, 10 passaggi fra viste, 9 viste singole da riesaminare e un caso senza evidenza sufficiente. La classificazione deriva dalle etichette del registro. Per rileggere i fotogrammi cercare video, inizio e fine esclusa in **Senza analogo**.
- I 3.464 cambi di [passaggi.csv](../data/recordings-index/passaggi.csv) coincidono con inizi di intervallo della [cronologia](../data/processo-mutui/cronologia.csv). Il testo originale può differire dal titolo verificato successivamente. La scheda **Cambi** effettua un conteggio indipendente. Considera solo segmenti contigui di una stessa pratica C01–C23 nello stesso video con due analoghi distinti. Su 1.499 coppie, 684 hanno già un collegamento nel grafo operativo prima dei cambi di finestra, 720 corrispondono ai 139 nuovi collegamenti di consultazione, 95 restano senza arco diretto (48 coppie distinte). Filtrare «Senza arco diretto» per trovare tempi e schermate. Tra questi figurano caricamenti, avvisi e salti da report a imbarco. La successione non autorizza a saltare la validazione. La scheda **Coppie da verificare** ordina le 48 coppie per frequenza e riporta gli intervalli. Per 42 coppie è possibile proporre un percorso con una o due finestre intermedie, senza effetti né condizioni sugli archi. Il percorso è un’ipotesi da confrontare con il video. Per le altre sei chiedere il gesto a MOL. Restano aperte tutte le coppie fino al riscontro.
- Il catalogo riunisce **1.371 voci con video e tempo** fra 283 schermate, 520 passaggi semantici, 295 campi o trasferimenti e 273 condizioni. Le [269 chiavi](../data/recordings-index/campi.csv) sono collegate alle rispettive sezioni e comprendono 90 di lettura, 10 obbligatorie nell’esercitazione, 78 condizionali, 4 facoltative e **87 da verificare**. Le regole di sezione non provano l’obbligatorietà bancaria. Il confronto automatico riguarda quattro dati del caso, la validazione anagrafica in salvataggio, la nota, la matrice e l’attributo. Redditi, formule, cointestatari, documenti e condizioni speciali richiedono anche il controllo dell’operatore. L’operatore può segnalare anche carenze ulteriori rispetto al fascicolo sintetico. Il confronto binario può rifiutare un Excel risalvato.
- Mancano prove autonome per Home, lista vuota, monitoraggio, assegnazione, alcune pagine di istruttoria e delibere precedenti. I sei pannelli locali di verifica ed esito sono ricostruzioni. FICS, Scheda Privati, Scheda Immobili e GEP hanno riferimenti storici e rimangono esterni al percorso principale. Restano aperti i permessi reali, il criterio di lock, la conferma su video di un inoltro con attributo VOUCHER, le eventuali eccezioni ai vincoli e le risposte dei servizi remoti.

## Confronto con le registrazioni

[Specifica del processo](processo-mutui.md) · [Struttura del grafo](../data/processo-mutui/README.md) · [Chiusura del data entry](adr/0075-catalogo-mutui.md) · [Grafo eseguibile](adr/0073-grafo-mutui-e-desktop.md)

I tempi sono relativi al singolo video V01–V12, in ore, minuti e secondi. La seconda colonna documenta una schermata, un gesto o un esito. Quando il gesto è fuori inquadratura vale solo la lettura dello stato. La terza colonna indica come ripetere il passaggio con il parametro `percorso`. Per le singole occorrenze consultare il [confronto locale](#rigenerare-e-navigare-il-confronto-locale).

| Funzione | Riscontro in registrazione | Ricostruzione e limiti |
|---|---|---|
| Ricerca Q-Task e apertura | V01 00:00:29.312, 00:00:54, 00:00:59.312 | `qsearch`, `qlist`, `qcase`. Sezioni comprimibili, chiavi, stato, archivio, tabella e strumenti. La ricerca per identificativo permette di passare a un altro caso del catalogo. Alcuni filtri sono illustrativi. |
| Incarico e produttore | V02 00:06:49, V04 00:28:22, V08 00:04:07 | `producer`. Finestra, ricerca per codice o ragione sociale, scelta e ritorno alla testata. Elenco fittizio. |
| Persone e recapiti | V01 00:15:49–00:15:54, V02 00:08:27, V05 00:57:24, V07 00:12:09 | `people`, `person`, `contacts`. Popup spostabile sopra PEF, ruoli, anagrafica, documento e recapiti per persona. Lo zero in CF riproduce un espediente osservato. Nessuna verifica fiscale reale. |
| Immobili e catasto | V01 00:27:49–00:29:24, V07 00:31:00 | `property` sopra la visura sintetica. Foglio, particella, subalterno e valore nella pratica e nel report. Lo sfondo dipende dalla finestra selezionata nei filmati. |
| Dati aggiuntivi | V01 00:05:28 e 00:41:54, V04 00:32:48, V10 00:41:08 | `data`, `editall`. Griglia a tre colonne, testo blu, modifica complessiva con scorrimento, salvataggio e annullamento. I pulsanti per sezione facilitano l'esercitazione. |
| Finanziamento, Fondo, SAL, surroga e assicurazione | V02 00:05:36, V03 00:04:50 e 00:16:13, V05 00:27:36 e 00:57:24, V06 00:13:06 e 00:41:42, V08 00:29:24, V10 00:44:18, V11 00:28:18 | `loan`, `fund`, `sal`, `transfer`, `insurance`. Sezioni secondo il caso, elenchi parziali e importi italiani. Ipotesi di ipoteca al 180%, rapporti su prezzo e stima, SAL corrente e finale. |
| Nota Checklister e note dell'incarico | V01 00:25:58, 00:42:11–00:42:19, V08 00:03:18–00:03:40 | `notes`, `qnotes`, `noteform`. La nota in Dati aggiuntivi va riportata separatamente nello storico. Validazione locale del testo e dei caratteri. |
| Report e file | V01 00:42:27–00:43:01, V03 00:37:18, V09 00:24:00 | `reports`, `matrix`. Verifica numero, raggruppamento dei campi, Excel a un foglio con celle di testo. Impaginazione e contenuti ridotti rispetto a Report Server. |
| Imbarco | V01 00:43:02–00:43:21, V02 00:33:11–00:33:27, V07 00:48:11 e 00:48:27 | `qdocs`, `upload`. Categoria, tipo, file, note, indicatori e tabella. L'allegato è verificato in memoria senza trasmissione al server. |
| Attività e comunicazioni | V02 00:33:30–00:33:33, V09 00:24:45–00:24:50 | `tasks`, `comms`. Stato filtrabile e tabelle ridotte. Nessun invio. |
| Workflow e riesame | V01 00:43:41.250–00:43:47.125, V02 00:33:37.562–00:33:43.688, V07 00:48:05–00:49:08, V11 00:32:27.625–00:32:39.125 | `check`, `compile`. Stato e storico dell'incarico. Le coppie prima/dopo dello stesso incarico sono negli archi del grafo. `wait` e `archive` riproducono stati consultati in V05 00:03:24 e 00:06:06.438. |
| BSpace e procedure | V01 00:09:12, V02 00:00:24 | `portal`. Ricerca locale, preferiti, accessi alle applicazioni. I collegamenti interni sono simulati. |
| Ricerca PEF 3.0 | V01 00:01:13.125–00:01:22.750, V03 00:00:25.188 | `search`, `loading`, `p1`. Filtri, attesa animata ed elenco. `home` e `empty` sono varianti ricostruite. |
| Elenco, scorrimento, evidenze, azioni | V01 00:01:25.438 e 00:01:36.875, V02 00:00:34.250, V04 00:00:56, V05 00:01:08.312 e 00:06:23.375 | `p1`–`p3`, `reason`, `menu`. Due tabelle, colonne fisse, troncamento Lato, tooltip e ATT → LAV. `monitor` e `assign` sono ricostruzioni senza conferma visiva autonoma. |
| Sospensione e abbandono | V05 00:06:23.375 e 00:46:46.875, V06 00:11:24.312 | `suspend`, `abandon`. Motivazione e conferma simulate. Per alcune pratiche è documentato solo lo stato risultante. |
| PEF 2.0, soggetti e segnalazioni | V01 00:02:06, 00:03:12, 00:03:24–00:03:48, V11 00:02:24–00:02:32 | `p4`, `alerts`. Presa visione per soggetto, indicatore e blocco del pulsante di avanzamento in VEP. `resolutions` resta un passaggio ricostruito. |
| Fidi e tooltip | V01 00:04:12, V05 00:06:48–00:06:54, V07 00:04:19 e 00:05:13 | `p5`–`p8`. Griglie di fidi e garanzie, descrizioni al passaggio, fondo e ipoteca anche in ordine inverso. L'istante del singolo tooltip varia. |
| Note e uscita PEF | V01 00:06:24 e 00:08:48, V03 00:37:52, V04 00:01:36 | `p9`, `note_open`, `instruction`, `save`. Espansione, scorrimento, avvertenza, annullamento e conferma. La conferma di salvataggio è un facsimile. |
| PEF autonoma e ingrandimenti | V12 00:00:05 e 00:00:44 | `diretta=1` per aprire il dettaglio senza cornice, menu compatto per le schede nelle finestre strette. Il pannello DevTools e la sequenza continua di zoom non sono emulati. |
| Documenti PEF | V01 00:16:42, V03 00:28:06, V06 00:02:06 | `documents`. Barre per soggetto e gruppo, filtri per categoria, stampa e acquisizione, icone, spiegazione al passaggio e ritorno alla lista. Salva Allegati apre una cartella simulata. |
| Lettore interno e contenuto degli allegati | V01 00:18:20 e 00:28:13, V02 00:17:57, V03 00:28:54 | `viewer`. CaReN, visura, rapporto rata/reddito, preventivo, dichiarazione generica per altri documenti. Attesa, messaggio di estrazione, numero pagina, zoom, rotazione e cursore. I PDF sono pagine HTML sintetiche. Nessun OCR o editor PDF reale. |
| DeskWorkflow / PriceLab | V01 00:09:36, 00:09:48, 00:10:06 e 00:12:48, V05 00:23:54 | `offers`, `price`, `print`. Filtro numero, selezione, gruppi, confronto contratto e proposta, stampa su due pagine sintetiche. Le condizioni sono esempi. |
| OneDrive, SharePoint, listini e manuale | V02 00:05:48 e 00:28:36, V05 00:26:54 e 00:50:06, V06 00:07:12 | `files`, `tariffs`, `handbook`. Finestra documenti, tabelle evidenziate, copertina, pagina e zoom. Contenuto ridotto. |
| Perizia esterna e strumenti locali | V04 00:08:27–00:08:34, V06 00:27:18, V01 00:20:36, V07 00:45:06–00:45:12 | `pdf`, `explorer`, `sticky`, `calc`. La cartella è visibile. L'identificazione di Note Windows nel registro è incerta. Appunto e operazioni aritmetiche sono locali. |
| Excel e posta | V03 00:04:35, V08 00:07:42, V09 00:05:48, V11 00:28:18, V05 00:46:24, V07 00:43:14 | `sheet`, `checklist`, `outlook`. Tabelle, spunte per il caso, posta simulata e menu Microsoft 365. |
| Web e verifica partita IVA | V02 00:31:24.375, V03 00:21:30–00:21:36, V09 00:13:59.938, V10 00:43:45.500 | `bing`, `google`, `iva`, `result`. Risultati locali. Nessuna interrogazione dell'Agenzia. |

### Applicativi documentati da immagini storiche

Nei dodici video manca un'apertura verificabile di queste interfacce operative. Un richiamo nel parlato, in una nota o nel portale non fornisce un tempo di visione dello schermo. Le sequenze seguenti derivano dalle [transizioni storiche](../processes/bper-p1/transizioni/).

| Vista | Evidenza disponibile | Funzioni simulate |
|---|---|---|
| AS400 / FICS | Immagini 11–19. Richiami V01 00:06:24 e 00:08:00, V04 00:03:53 e 00:28:46, V06 00:30:24 | `f11`–`f19`. Terminale 24 × 80, menu, scelta 30, Prestipula 01, dati, tassi, imposta, Invio/F12/F3. Le altre funzioni visualizzate rimangono illustrative. |
| Scheda Privati | Immagini 02–03 e schede dell'archivio. Richiamo V06 00:23:17 | `private_search`, `private`. NDG o ragione sociale, scheda puntuale, redditi, uscite, nucleo e note. |
| Scheda Immobili | Immagini 06, 07 e 09.x. Nessun timestamp diretto. La visura in V01 00:28:13 è una fonte diversa. | `estate`, `estate_detail`. Codice o NDG, criteri catastali, sezioni, rischi, garanzie e accesso alla perizia. |
| GEP | Immagini 10.1.x e 10.2.x. Nessun timestamp diretto. | `gep`, `gep_files`. Ricerca per immobile, proprietario e identificativi, albero della perizia e allegati. DOWNLOAD apre un facsimile locale. |

Word e le varianti esterne `office`, `manual`, `otherfiles`, `othersearch`, `otherbing` e `othercalc` sono controlli negativi del simulatore e rimangono fuori dal conteggio delle funzioni osservate.

### Avvisi e uscite

- V03 00:12:19 mostra l'elenco del documentale scorrendo la checklist finanziaria. V08 00:13:16 e 00:15:54 mostrano **PDCGPC0002A**. Usare [apertura con avviso](http://127.0.0.1:8765/?percorso=p4&modal=1). Conferma prosegue. Il ritorno all'elenco con Annulla è simulato.
- V06 00:38:39 mostra un errore Java in ingresso. [Riproduci l'errore](http://127.0.0.1:8765/?percorso=access_error) e chiudi la scheda della pratica. Il messaggio è riprodotto come testo. La causa remota è ignota.
- V03 00:37:52, V06 00:15:32–00:15:36 e V01 00:44:02 consentono di confrontare l'uscita e la pagina di logout. Il pulsante di uscita interno apre l'avvertenza. La X sulla linguetta superiore chiude la scheda.

### Scarto visivo prima e dopo nella prova storica

Le miniature RGB 160 × 90 misurano lo scostamento di ciascun fotogramma dal centro dell’intervallo. La prova ha usato 81 viste iniziali e 102 catture aggiornate a 1440 × 900. Le seconde comprendono 14 stati aggiuntivi, quattro varianti del lettore e tre stati di avviso o uscita. Le verifiche complementari hanno usato 1280 × 720, 1912 × 1012 e, per la navigazione compatta, 430 × 475.

Confronto rispetto a `40ba10b` sui **3.657 intervalli** con la stessa vista disponibile in entrambe le versioni. Il ritaglio stimato esclude parte dei margini Teams. Si confrontano i valori RGB ridotti a 96 × 60, con la stessa ponderazione per ogni intervallo. La media degli scarti assoluti per canale va da 0 a 255. La metrica misura colori e ingombri, ha poca sensibilità al testo e risente dei margini, dello zoom e del contenuto. Non esprime una percentuale di fedeltà.

| Vista | Intervalli | Prima | Dopo |
|---|---:|---:|---:|
| Tutte le coppie | 3.657 | 35,47 | 33,77 |
| Stampa proposta | 101 | 75,56 | 44,42 |
| Manuale | 35 | 89,18 | 19,42 |
| PDF esterno | 34 | 82,89 | 43,90 |
| Dati aggiuntivi | 323 | 21,78 | 21,02 |
| Immobile | 72 | 29,61 | 29,25 |
| Visualizzatore PEF | 1.450 | 38,62 | 39,34 |
| Ricerca proposte | 17 | 42,53 | 43,51 |
| Inserimento persona | 92 | 16,76 | 17,30 |
| Caricamento | 19 | 16,67 | 21,06 |

Le differenze residue più importanti riguardano le pagine interne dei PDF, le cartelle e i listini, la densità di alcune griglie, le icone e la posizione delle finestre. Per il caricamento il fotogramma dipende anche dalla fase dell'animazione. Il riscontro sul singolo intervallo ha priorità sulla media. Le catture sintetiche senza predecessore hanno la colonna precedente vuota.

## Rigenerare e navigare il confronto locale

Servono i file LFS completi, FFmpeg, Python 3.12 con NumPy, Pillow e Playwright, Chromium e il simulatore locale sulla porta 8765. Per un eseguibile Chromium già installato impostare `CHROME_PATH`. Con il server avviato, dalla radice del progetto eseguire in un secondo terminale

```bash
python bper-emulator/confronta_mutui.py --out outputs/fedelta --cache outputs/cache-video-privata
```

Per confrontare una versione precedente aggiungere `--prima PERCORSO` verso una cartella di PNG denominati per nodo, con identici casi sintetici, dimensioni e scala. Usare `--riusa` solo se miniature e catture sono già state generate per le stesse sorgenti. Questa opzione salta anche la verifica delle impronte.

Aprire `outputs/fedelta/indice.html`, selezionare i file originali da `data/recordings` e scegliere video, applicazione e intervallo. Un clic sulle immagini apre le catture a piena risoluzione. La ricerca nelle funzioni dà accesso ai tempi del catalogo. I due CSV sono `confronti.csv` e `funzioni.csv`. Il lettore usa file locali, i video non vengono incorporati nell'HTML. La cache contiene miniature di materiale riservato. Conservare tutti questi risultati localmente e fuori dai dataset di addestramento.

Le verifiche funzionali sono in [bper_mutui.cjs](../tests/browser/bper_mutui.cjs) e [test_bper_confronta_mutui.py](../tests/test_bper_confronta_mutui.py). I test del browser esercitano il percorso completo fino al cambio di stato, i blocchi della matrice, le varianti di pratica e i ritorni dal documentale. Le prove del confronto controllano la scelta della pagina, la sequenza del registro, le anteprime e gli avvisi. Sono stati controllati separatamente l'HTML autonomo, l'apertura del foglio con openpyxl e la ricerca del tempo nel video locale.
