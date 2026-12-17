# Data entry mutui · Riscontri e simulazione

La [guida del processo e delle eccezioni](processo-operativo-data-entry.md) descrive il grafo eseguibile e il registro filtrabile. Il percorso ordinario può fermarsi prima dell’inoltro con **Verifica data entry → Completa data entry**. Per segnalare una carenza o un dato discordante usare **Registra anomalia** e indicare la fonte.

Il punto di arrivo è la consegna dell'incarico Q-Task da **Preistruttoria / Checklist** a **Istruttoria / Compilazione PEF**. La PEF può avere un altro stato. Per riesami, sospensioni e pratiche già archiviate si considerano i dati e i vincoli che l'operatore incontra tornando sulla pratica. L'esito del credito resta fuori dal percorso.

[Avvio dell'emulatore](../bper-emulator/README.md) · [Specifica e casi](processo-mutui.md) · [Video e impronte](../data/recordings-index/video.csv) · [Registro dei passaggi](../data/recordings-index/passaggi.csv) · [Cronologia](../data/processo-mutui/cronologia.csv) · [Scelta tecnica](adr/0074-chiusura-data-entry.md)

## Ripetere la chiusura

1. Avvia `python bper-emulator/serve_bper_simulator.py`. Apri [Ricerca incarichi](http://127.0.0.1:8765/?percorso=qsearch&caso=mutui-001). Con **Cerca** apri la riga trovata. F3 o F4 apre la guida. In FICS, F3 ha la funzione di menu e F4 mantiene la guida.
2. Verifica Persone, immobile, PEF e relativi allegati. In **Dati aggiuntivi → Modifica** aggiorna i dati, copia il testo della **Nota Checklister** e salva. La scheda **Note** dell'incarico ha un proprio storico. Apri **Inserisci**, scegli **Note Arad** o **Nota Anal**, incolla e salva.
3. In **Report Server** verifica IdIncarico e scegli **View Report → Excel**. Controlla la matrice. **Documenti → Imbarca** apre la finestra dell'incarico. Scegli **Pratica**, **Altro doc richiedenti** e il file .xlsx appena esportato. Lascia disattivati Incompleto e Scaduto. Salva e riscontra la riga.
4. In **Workflow** seleziona Istruttoria e Compilazione PEF, con l’attributo previsto dal caso, CONSAP, VOUCHER o vuoto. Premi **Esegui transizione** e leggi stato e storico. Per ripetere scegli **Ripristina caso**.
5. Prova anche a procedere senza allegato, con un foglio diverso o dopo un nuovo salvataggio dei dati. Il simulatore richiede una nuova esportazione e un nuovo imbarco se i dati sono stati risalvati. CSV rimane disponibile per ispezione.

La corrispondenza esatta della nota, il confronto binario dell'Excel, le formule e i messaggi di blocco sono **regole dell'esercitazione**. Anche un foglio risalvato in Excel può differire. Il rapporto rata/reddito e gli importi degli esempi non qualificano una richiesta. Le [366 pratiche e le quattro varianti](catalogo-mutui.md) sono sintetiche. Le 48 chiavi dell’atlante identificano il sottoinsieme delle catture. Il cambio di caso conserva i dati e le bozze nella sessione. Ricaricare la pagina azzera la sessione.

## Come leggere la mappa

I tempi sono relativi al file V01–V12, in ore, minuti e secondi. La seconda colonna documenta una superficie, un gesto o un esito. Quando il gesto è fuori inquadratura vale solo la lettura dello stato. La terza descrive il comportamento dell'emulatore con gli identificatori di `percorso`. Per il dettaglio di ciascuna occorrenza usare l'indice descritto sotto. Un collegamento a una sezione lascia aperta l'obbligatorietà del singolo campo.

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

## Controllo delle registrazioni

I 12 MP4 coprono **07:27:59,595**. Sono state verificate le impronte SHA-256 e la continuità del registro. La decodifica ha letto **432.568 fotogrammi nativi**. La differenza rispetto ai 430.078 record dell'indice dipende da V12, con 5.335 fotogrammi nativi a 30 fps e 2.845 posizioni indicizzate a circa 16 fps. Per V12 si usano i tempi di fine esclusa. Le miniature RGB 160 × 90 servono a misurare lo scostamento di ciascun fotogramma dal centro dell'intervallo. I controlli visivi ravvicinati utilizzano fotogrammi selezionati a risoluzione originale. Per il parlato è stata consultata l'analisi multimodale già indicizzata.

I **3.464 cambi** di `passaggi.csv` cadono su inizi di intervallo della cronologia. Il testo del cambio è il dato del registro originale. Può divergere dal titolo verificato successivamente. I **4.478 intervalli** comprendono 637 microtransizioni. Per la prova si sono acquisite 81 viste iniziali e 102 catture aggiornate a 1440 × 900. Le seconde comprendono i 14 stati aggiuntivi, quattro varianti del lettore e tre stati di avviso o uscita. Verifiche complementari a 1280 × 720, 1912 × 1012 e, per la navigazione compatta, 430 × 475.

- Il titolo verificato suggerisce 4.347 abbinamenti. Altri 5 hanno un unico candidato coerente con l'applicazione. Un segmento di V10 è attribuito direttamente all’avvertenza di uscita dopo rilettura. La scelta precede la misura. Una corrispondenza di titolo non garantisce identità di controlli, documento, pratica o posizione di scroll.
- **125 intervalli restano senza analogo**. Comprendono 47 di Teams/desktop, 35 di PEF 2.0, 21 di Q-Task, 17 del documentale, 3 di Nuova PEF, un intervallo browser e uno non identificato. Si incontrano in particolare schermate miste e passaggi rapidi.
- Dei 1.450 abbinamenti al lettore PEF, 155 riguardano CaReN, 72 la visura, 42 il preventivo e 32 il rapporto rata/reddito. **1.149 usano il facsimile generico**. In quei casi il confronto riguarda soprattutto cornice, strumenti e ingombri.
- Il catalogo generato espone **1.371 voci con video e tempo**, ripartite fra 283 schermate, 520 passaggi semantici, 295 campi o trasferimenti e 273 condizioni. È l'inventario della fonte. L'implementazione copre le operazioni indicate nella mappa. Le [269 chiavi del simulatore](../data/recordings-index/campi.csv) rimangono riferite alle rispettive sezioni.

### Evidenze puntuali aggiuntive

- V07 00:48:49.000 e 00:49:06.000 mostrano Checklist e poi Compilazione PEF per C19. Il confronto include le nove coppie di testate dei nuovi incarichi. Le [riletture](../data/recordings-index/riletture.csv) distinguono la selezione in Workflow dalla testata successiva anche per V10.
- V10 00:44:29.312–00:44:31.000 è l’avviso PDCGPC0012A di uscita. L’etichetta storica «Modale Avviso Sospendi» è conservata fra le fonti. Lo stato SOS è attestato in V05 su un’altra pratica.

- V03 00:12:19 mostra l'elenco del documentale scorrendo la checklist finanziaria. V08 00:13:16 e 00:15:54 mostrano **PDCGPC0002A**. Usare [apertura con avviso](http://127.0.0.1:8765/?percorso=p4&modal=1). Conferma prosegue. Il ritorno all'elenco con Annulla è simulato.
- V06 00:38:39 mostra un errore Java in ingresso. [Riproduci l'errore](http://127.0.0.1:8765/?percorso=access_error) e chiudi la scheda della pratica. Il messaggio è riprodotto come testo. La causa remota è ignota.
- V03 00:37:52, V06 00:15:32–00:15:36 e V01 00:44:02 consentono di confrontare l'uscita e la pagina di logout. Il pulsante di uscita interno apre l'avvertenza. La X sulla linguetta superiore chiude la scheda.

### Scarto visivo prima e dopo nella prova storica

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
