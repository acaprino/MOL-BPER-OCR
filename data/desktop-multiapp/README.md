# Desktop multiapplicativi

[Atlante offline](indice.html) · [Copertura e audit](#copertura-e-audit) · [Dati quantitativi](rapporto.json) · [Audit per file](audit.jsonl) · [Piano e risultati](matrice.csv) · [Copertura](copertura.csv) · [Contratto di utilizzo](../../docs/adr/0077-desktop-multiapp.md)

Aprire `indice.html` in Chromium o Firefox aggiornato mantenendo la struttura del repository. La galleria funziona da file locale. Il pannello iniziale contiene il confronto prima e dopo. Si può cercare per ID, selezionare un preset e combinare i filtri. Frecce destra e sinistra per sfogliare, Esc per chiudere. Il comando dei riquadri alterna geometrie, campi e immagine libera. La vista 1:1 usa i pixel del PNG. I dettagli compressi sono incorporati nell’HTML, la decodifica richiede DecompressionStream. Le miniature sono solo anteprime del browser.

Le [misure DINOv3 del 17 dicembre](../../docs/riconoscimento-schermo-intero.md#prova-desktop-multiapp-del-17-dicembre-2026) riguardano il piano da 3.165 esempi e i 200 monitor di robustezza. Il controllo interno è stato letto a candidati fissati. Per una successiva decisione indipendente serviranno nuovi casi riservati. I 200 monitor del controllo precedente restano separati.

## Perimetro e split

Il [manifest](manifest.jsonl) è l’inventario unico di **4.905 schermate**, tutte in `immagini/`. Per aprire una schermata usare `file`, relativo a questa cartella. Per unire audit, esempi e riferimenti usare `id`. Il [navigatore del processo](../processo-mutui/indice.html) legge gli stessi record e gli stessi PNG. L’atlante si apre su **Tutte**. Il filtro **Utilizzo** distingue gli esempi d’addestramento dai casi riservati, anche quando lo split di origine coincide.

| Utilizzo | PNG | In `examples.jsonl` | Impiego consentito |
|---|---:|:---:|---|
| `addestramento` | 2.301 | Sì | Fit |
| `validazione` | 832 | Sì | Scelta di candidato e soglie |
| `test` | 772 | Sì | Controllo interno sigillato |
| `consultazione` | 600 | No | Ispezione e confronto |
| `controllo_congelato` | 200 | No | Controllo precedente immutabile |
| `test_robustezza` | 200 | No | Verifica di robustezza a candidato fissato |

Il solo ingresso DINOv3 è [examples.jsonl](examples.jsonl), derivato dalle 3.905 righe con `ammesso_trainer=true`. Il fit usa solo `split=addestramento` di questo ingresso. La selezione sul solo split del manifest includerebbe 399 immagini destinate alla consultazione. Le immagini con misure mancanti conservano valori nulli e il motivo in `limiti`. Gli identificativi di provenienza, gli usi dichiarati alla fonte e le decisioni pregresse disponibili sono in `origine`. I relativi nomi di file sono riferimenti d’archivio. I collegamenti attivi puntano tutti a `immagini/desktop-NNNNNN.png`.

I 216 fascicoli in [pratiche.jsonl](pratiche.jsonl) comprendono i 96 del piano iniziale, i 26 della beta PEF, i 48 della guida del processo e i 46 profili già noti presenti nei test di robustezza. Per i negativi senza pratica il riferimento può essere nullo. Il trainer verifica le impronte del manifest e degli esempi e legge l’intero monitor. Gli ID, i riquadri, la pratica e il testo DOM servono alla supervisione e restano fuori dall’input visivo.

**Finestre piccole.** Le 360 scene da `desktop-004486` a `desktop-004845` entrano in addestramento. Le 60 successive, fino a `desktop-004905`, restano in validazione su pratiche diverse. Le sei classi hanno ciascuna 60 esempi aggiuntivi per il fit e 10 per la validazione. Fra le pagine acquisibili, 198 nuove immagini del fit e 33 della validazione occupano meno del 45% del monitor. Ogni finestra viene disegnata nella dimensione prevista dal piano. Si possono confrontare [Soggetti](immagini/desktop-004740.png), [Note espanse](immagini/desktop-004581.png) e [Q-Task](immagini/desktop-004593.png) sullo stesso formato di monitor.

**Estensione beta PEF.** I 320 PNG da `desktop-004166` a `desktop-004485` appartengono alle sole pratiche sintetiche `schermo-145`–`schermo-170` di addestramento. Le prime 256 immagini riproducono cinque configurazioni in quattro varianti ciascuna. Le ultime 64 aggiungono sei profili per completare il confronto con le configurazioni e gli stati osservati in V04, V05 e V06. Le acquisizioni di `schermo-168` e `schermo-169` si fermano ai soggetti per rispettare il blocco all’accesso ai fidi.

Le 161 finestre libere e le 159 massimizzate comprendono passaggi sul Tipo BMB, BMM e BMS, terza e quarta riga soggetto, due fidi con ordine variabile delle ipoteche e note sia compatte sia espanse. Solo il testo aperto su BMB riceve la chiave `tooltip_descrizione_bmb`. I [riscontri per campo](../processo-mutui/riscontri-pef-beta.csv) contano ogni chiave una volta per immagine positiva.

Le 96 pratiche del piano appartengono a 12 famiglie, ciascuna con quattro casi di addestramento, due di validazione e due di controllo. Le due famiglie prima casa CONSAP hanno canali distinti. Si generano le viste consentite dalla pratica, ad esempio le righe con garanzia pubblica richiedono il Fondo. Per ciascuna vista e split sono previste una finestra massimizzata, una libera, una con applicativo retrostante e una coperta, tranne il desktop vuoto. Nel training si aggiungono affiancamento, uscita dal monitor e una seconda finestra libera. La matrice aumenta la quota delle nove viste, ripete i contesti più rari e completa ogni coppia pratica-vista ammissibile con almeno una scena pulita. Le note compatte e quelle espanse hanno obiettivi distinti di copertura.

- `addestramento` alimenta il fit. Per le patch, dopo l’estrazione per schermata, si campionano al massimo due volte i campioni della classe più rara senza ripetere indici. Il classificatore usa i pesi di frequenza già previsti. I conteggi grezzi restano disponibili.
- `validazione` serve alla scelta del modello e delle soglie.
- `controllo` è il test interno. `embed` lo salta salvo scelta esplicita di `--include-test`. Fissati candidato e soglie si usa `check` con lo split di controllo. I tre split condividono l’emulatore, quindi serve anche una verifica indipendente sul dominio finale.

I dati sono candidati per la testa di classificazione dello schermo. L’idoneità OCR, LiLT e le prestazioni DINOv3 richiedono misure distinte. Nessun addestramento è parte della generazione.

### Catalogo operativo

Le 122 chiavi `schermo-*` identificano le pratiche del trainer. Il catalogo operativo di 366 esercizi usa chiavi `mutui-*` e rimane esterno al trainer. Il [catalogo del simulatore](../../bper-emulator/README.md#catalogo-dei-366-esercizi) contiene 96 casi in cui i numeri di pratica e gli NDG compaiono anche nelle catture, associati a soggetti diversi. Per i collegamenti usare le chiavi complete. Escludere gli esercizi con numeri sovrapposti da eventuali importazioni future. Le 48 chiavi `mutui-*` presenti nell’inventario servono esclusivamente per consultazione e controllo congelato. Le immagini coprono 81 nodi e 48 varianti del piano. Il [registro operativo](../processo-mutui/registro.html) descrive 104 nodi complessivi.

## Come leggere una riga

| Gruppo | Significato |
|---|---|
| `id`, `file`, `sha256`, `origine`, `provenienza`, `strumento`, `seed` | Identità dell’immagine, generatore e impronta del PNG. `qualita.pixel_sha256` riguarda i byte RGB decodificati. |
| `caso_generatore`, `tipologia_gruppo`, `pratica_emulatore`, `tipologia`, `tipo`, `pratiche_visibili` | Gruppo sempre assegnato nel piano del trainer. La pratica attiva e la tipologia operativa sono nulle per il fuori processo. L’insieme delle pratiche rappresentate include in modo conservativo tutti i record della tabella, anche quelli oltre lo scroll. |
| `applicativo_esatto`, `piattaforma`, `formato`, `pagina`, `vista`, `step`, `step_grafo` | Il catalogo lega le varianti al nodo del [grafo](../processo-mutui/grafo.json). I nodi locali `esterno.*` e `estensione.word_case` sono definiti nel [catalogo](catalogo.json). Step nullo fuori dalle nove viste di acquisizione. |
| `stato`, `fase`, `stato_qtask`, `nel_processo`, `ruolo` | Stato della pratica e dell’incarico, anche quando il testo non è esposto. `successivo` identifica il segmento successivo della lavorazione. La presenza nel processo non implica lo scatto. |
| `scatto_atteso`, `classe_head`, `motivo_no`, `campi_richiesti`, `campi_assenti` | Esito per la finestra obiettivo. Un impedimento geometrico ha priorità sul motivo funzionale. Istruzioni, menu, Home, Ricerca e altri stati PEF fuori catalogo restano `pef_altra`. Le altre applicazioni, comprese quelle di supporto, sono `estraneo` per la testa PEF. |
| `dimensione`, `window_box`, `viewport_box`, `foreground_box`, `window_original`, `viewport_original` | Monitor in pixel e rettangoli [sinistra, alto, destra esclusa, basso escluso]. Le coordinate originali possono superare il monitor. Le altre sono ritagliate al monitor. Nessuna finestra sul desktop vuoto. L’adattatore usa solo in quel caso il monitor come segnaposto senza bersaglio. |
| `visibilita`, `occlusioni`, `dialoghi`, `altre_finestre` | Frazione geometrica del viewport originale visibile dopo il taglio e le coperture esterne. I dialoghi interni sono elencati a parte. La finestra obiettivo può essere in parte dietro un’altra. Le finestre secondarie hanno annotazioni proprie. |
| `zoom`, `ui_scale`, `variante`, `container`, `sfondo`, `tema`, `barra`, `difficolta`, `scroll` | Zoom di layout in percentuale, fattore dispositivo, configurazione della scena, difficoltà e spostamenti DOM in pixel CSS. Lo zoom è richiesto al layout. Alcune superfici hanno contenitori a dimensione fissa. |
| `campi_leggibili` | Nome, valore e rettangolo del frammento visibile, eventualmente riga ed etichetta. `testo` indica testo privo di identificatore di dominio. I frammenti multilinea portano `parziale`. Una lista vuota è prevista in assenza di testo certificabile. |
| `fonte_forma`, `riferimenti`, `video_scenario`, `riscontro`, `estensione` | Riferimenti a tempi del [grafo](../processo-mutui/grafo.json), delle viste dell’emulatore o della [specifica](../../docs/processo-mutui.md). `pagina_video` indica una pagina documentata, `contesto` una ricostruzione e `documentazione` una fonte non video. `simulazione` identifica scenari aggiunti. Il video di scenario riguarda la famiglia di pratica. |
| `split`, `uso` | Unica assegnazione del fascicolo. `ammesso_trainer` decide l’inclusione negli esempi. `uso` distingue i controlli congelati dal test interno. |

Per lo step 6 il tooltip di un fido ordinario usa `tooltip_descrizione_fido`. Il valore CONSAP è riservato alla relativa linea. Per lo step 9 la politica della testa ammette l’anteprima riconoscibile. Per l’estrazione completa usare `nota_integrale` e la regola del [lettore](../../docs/adr/0064-doppia-lettura-nota.md). Il campo è vero solo se la concatenazione dei frammenti leggibili coincide con il testo sintetico, trascurando gli spazi.

Il generatore misura le righe DOM con Range, verifica il clipping, controlla il primo elemento in sei punti della regione e scarta intersezioni con finestre coprenti. I tooltip hanno gestione distinta per i livelli trasparenti agli eventi del mouse. I campi form sono conservativi. Clipping subpixel, font, testo coperto all’interno di singoli glifi e parti prive di identificatore rendono possibile qualche omissione. Non sono trascrizioni manuali del monitor.

## Copertura e audit

Le 3.905 schermate ammesse al trainer comprendono 1.796 acquisizioni attese e 2.109 rifiuti. Delle 2.301 immagini di addestramento, 1.587 sono scene pulite (69,0%). Fra le 1.256 acquisizioni attese in addestramento, 1.150 sono pulite (91,6%).

[Confronto fra i lotti](#prima-e-dopo) · [Audit storico](#esame-dei-file-precedenti) · [Esempi per step PEF](#composizione-degli-esempi-del-trainer) · [Variazioni e fonti](#variazioni-e-fonti) · [Riproduzione](#riproduzione)

La base è il commit `872da74c2f77ebeea4c893a388fe65424578065f`. I 1.000 monitor iniziali conservano i byte, le assegnazioni di split e le informazioni di provenienza. Il consolidamento dei primi 3.949 monitor cambia i percorsi e gli ID senza ricampionare le immagini. Il registro conserva l’associazione con i nomi precedenti. Nessun fotogramma dei clienti è entrato nel dataset. I 216 monitor aggiunti dopo il consolidamento hanno ID da `desktop-003950` a `desktop-004165`. Le prime 180 schermate sono viste PEF semplici, 18 per step da 1 a 9 e altre 18 con nota espansa. Seguono 6 esempi per ciascuna delle viste Word, terminale AS/400 di magazzino, FICS, incarico Q-Task, documenti Q-Task ed Excel. In 18 di questi esempi è visibile una seconda finestra. Le 216 schermate entrano soltanto nel fit.

### Prima e dopo

| Indicatore | Prima della revisione | Ora |
|---|---:|---:|
| PNG complessivi | 1.000 | 4.905 |
| Risoluzioni complessive | 37 | 47 |
| Pratiche identificate | 94 | 216 |
| PNG ammessi al trainer | 800 | 3.905 |
| Addestramento | 399 | 2.301 |
| Validazione | 201 | 832 |
| Test interno del piano | 200 | 772 |
| Pratiche del piano | 48 | 122 |
| Acquisizioni attese nel piano | 284 | 1.796 |
| Rifiuti attesi nel piano | 516 | 2.109 |
| Risoluzioni del piano | 11 | 16 |
| Nodi del grafo di riferimento | 81 | 81 |
| Viste del piano | 81 | 129 |

Il piano attuale esclude le 600 immagini di consultazione, le 200 del controllo precedente e le 200 di robustezza. La scelta mantiene indipendenti i 772 test interni e previene il riuso per il fit di osservazioni prive di misure affidabili. Le ripartizioni del [rapporto JSON](rapporto.json) distinguono inventario, usi ed esempi.

### Esame dei file precedenti

Ogni PNG locale dei due corpus e delle quattro fixture di regressione ha una riga di [audit](audit.jsonl). Sono stati letti i pixel di ciascun file e controllati integrità, geometrie disponibili, contrasto, densità dei bordi, aree chiare, vicinanza visiva e coerenza delle annotazioni. L’esame visivo ha usato tavole con tutti i file e approfondimenti mirati. Non costituisce una trascrizione manuale a grandezza originale di ogni schermata.

Sono emersi 628 record con almeno un segnale, inclusi i quattro stress test intenzionali. I segnali possono sovrapporsi e comprendono indicazioni di provenienza, somiglianze ed eccezioni ammesse.

| Riscontro | File | Intervento |
|---|---:|---|
| Uso dichiarato incompatibile con il ruolo storico | 100 | L’indice effettivo conserva il valore originario e impedisce l’uso al fit. Le attribuzioni precedenti erano 71, 13 e 16. |
| Finestra senza rettangolo annotato | 100 | Rimane in robustezza. Nel piano le geometrie derivano dal rendering. |
| Testo PEF ridisegnato nella modalità A | 6 | Escluso dal trainer. |
| Metà schermo inutilizzata nel layout affiancato | 134 | Due applicazioni vere dell’emulatore occupano le due porzioni. |
| Word con doppia cornice | 48 | L’applicazione disegna una sola cornice. |
| Tooltip richiesto senza riscontro nel vecchio DOM | 36 | Lettura del tooltip reso e confronto con i campi obbligatori. |
| Riquadro interno Scheda Privati senza campi annotati | 8 | Ispezione del documento interno e delle sue coordinate. |
| Note compatte | 48 | Doppia cattura per caso e indicatore separato di completezza. |
| Area con oltre il 90% di pixel molto chiari | 50 | Distinzione fra pagine sparse, finestre incomplete e caricamenti. |
| Dettaglio PEF stretto | 31 | Layout ampi per le scene pulite e rifiuti di visibilità nei casi limite. |
| Cattura segnalata parziale | 1 | Conservato il verdetto storico, senza promozione al fit. |

Il controllo precedente e la robustezza conservano 400 monitor congelati. I quattro riferimenti di regressione restano nella directory dei test. Fra i 600 record di consultazione, 316 hanno richiesto una rigenerazione per vista e 284 erano privi di segnali iniziali. Il [registro di tracciabilità](tracciabilita.csv) copre i 4.905 file e indica per i 1.000 precedenti un esempio analogo per funzione e, quando applicabile, split. Più immagini possono rimandare alla stessa configurazione. Il confronto non impiega pixel o fascicoli dei test per generare esempi di training.

Le 100 immagini create con strumenti generativi restano confinate alla robustezza. Comprendono 40 cornici con PEF nativa, 6 PEF ridisegnate, 24 terminali e 30 distrattori. Il bilancio iniziale era di 100 accettate e 45 scartate. Le 100 valutazioni individuali disponibili per le restanti immagini di robustezza sono conservate in `origine.decisione`.

### Composizione degli esempi del trainer

| Misura | Training | Validazione | Test | Totale |
|---|---:|---:|---:|---:|
| Pratiche | 74 | 24 | 24 | 122 |
| Pulite | 1.587 | 481 | 426 | 2.494 |
| Operative | 366 | 176 | 176 | 718 |
| Limite | 348 | 175 | 170 | 693 |
| Acquisizioni attese | 1.256 | 290 | 250 | 1.796 |
| Rifiuti attesi | 1.045 | 542 | 522 | 2.109 |
| PNG | 2.301 | 832 | 772 | 3.905 |

| Step PEF | Pulite train | Pulite val. | Pulite test | Acquisizioni complessive | Rifiuti geometrici |
|---|---:|---:|---:|---:|---:|
| 1 · Elenco | 171 | 29 | 24 | 244 | 14 |
| 2 · Data di creazione | 110 | 27 | 24 | 178 | 7 |
| 3 · Tooltip evidenza B | 61 | 11 | 9 | 98 | 7 |
| 4 · Soggetti | 177 | 34 | 24 | 258 | 14 |
| 5 · Fidi | 131 | 27 | 24 | 200 | 14 |
| 6 · Descrizione fido | 100 | 26 | 24 | 169 | 7 |
| 7 · Garanzia CONSAP | 55 | 9 | 7 | 88 | 7 |
| 8 · Ipoteca | 108 | 27 | 24 | 176 | 7 |
| 9 · Note | 237 | 58 | 48 | 385 | 21 |
| Totale | 1.150 | 248 | 208 | 1.796 | 98 |

Le viste 3 e 7 richiedono condizioni specifiche. Forzarle su ogni pratica produrrebbe esempi falsi. Tutte le coppie ammissibili hanno almeno una scena pulita. Le 180 note espanse pulite coincidono integralmente con i testi sintetici. Le 163 anteprime pulite sono segnalate come parziali. Lo scorrimento corretto dello step 2 evita la sovrapposizione della colonna fissa sulla data. Ogni acquisizione attesa contiene almeno un riscontro per tutti i campi richiesti dal relativo contratto.

| Classe della testa | Training | Validazione | Test |
|---|---:|---:|---:|
| elenco_pratiche | 372 | 79 | 69 |
| elenco_soggetti | 190 | 39 | 29 |
| gestione_fidi | 433 | 105 | 95 |
| note_da_richiesta | 261 | 67 | 57 |
| pef_altra | 280 | 142 | 132 |
| estraneo | 765 | 400 | 390 |

Le classi grezze hanno frequenze diverse. La quota di `estraneo` deriva anche da Q-Task, dai terminali e dagli strumenti operativi. Il campionamento per patch limita il rapporto massimo a 2 a 1 durante il fit e mantiene invariati i dati di valutazione. Non ci sono immagini replicate per aumentare il peso delle classi rare.

### Variazioni e fonti

- Il piano include 387 combinazioni vista-split. I 129 stati derivano da 81 nodi e 48 varianti locali, compresi i negativi. La [tabella multidimensionale](copertura.csv) espone le combinazioni effettivamente presenti.
- Il trainer comprende 1.495 scene PEF 2.0, 822 PEF 3.0, 573 Q-Task, 148 FICS, 93 PriceLab e 33 DeskWorkflow. I nove terminali FICS, le schede anagrafiche, immobili e GEP hanno ruolo successivo. Word nel processo è una simulazione di estensione.
- Il [rapporto](rapporto.json) distingue riferimenti di pagina, ricostruzioni contestuali, fonti documentali e simulazioni. Dati e pixel del piano sono sintetici.
- 1.511 finestre libere, 1.039 massimizzate, 442 con applicazioni dietro, 398 sovrapposte, 168 affiancate, 172 fuori monitor, 114 con Chromium e schede reali, 40 con pannello, 12 col contenitore di riferimento e 9 desktop vuoti.
- Zoom al 90%, 100% e 110% per 1.084, 2.106 e 715 immagini. Il rendering è nativo. Il ridimensionamento per confronto visivo riguarda solo i descrittori di audit.
- I negativi comprendono Word, Excel, lettori PDF, calcolatrice, ricerca web, posta, terminali e gestionali bancari simulati fuori processo. Per Home, Ricerca e altri stati PEF il motivo di mancata acquisizione resta distinto dal riconoscimento dell’applicativo.

### Integrità e limiti

Le impronte dei 4.905 PNG sono tutte distinte, anche dopo la decodifica in RGB. Il confronto visivo calcola il vicino più prossimo su tutto l’inventario, incluse quattro fixture, con distanza quadratica media RGB su descrittori 48 × 27. La soglia 6 segnala le immagini più simili. L’atlante riporta il vicino e la distanza. Le segnalazioni sono diagnostiche. Il [rapporto](rapporto.json) riporta i conteggi aggiornati dei segnali e dei campi, comprese le finestre secondarie.

Il controllo di visibilità è geometrico e basato sul DOM. Le schermate di caricamento, i desktop vuoti e le finestre coperte possono avere un elenco vuoto. Nel registro storico i dati non più recuperabili sono nulli. Le simulazioni Office, desktop e applicazioni bancarie riproducono funzioni circoscritte. L’accuratezza su applicazioni reali resta da misurare.

Il controllo di isolamento comprende 198 profili sintetici locali, le pratiche del piano e quelle nelle tabelle secondarie. Sono stati esaminati generatori e contratti degli altri corpus dell’emulatore. Le raccolte remote Modal, incluse le 2.050 schermate di `emulator-hd-v1`, i corpus `emulator-shapes-*` e le correzioni `labels-7-8-v1`, erano prive di mount e credenziali in questo ambiente. I rispettivi PNG non sono stati verificati. La replica remota dichiarata è coperta solo tramite i 100 file locali. I dati reali riservati restano fuori dall’audit sintetico. Le verifiche di pubblicazione sono state eseguite durante la produzione dei dati. 

## Riproduzione

La riproduzione richiede Git con la storia del simulatore disponibile fino al commit `872da74`. L’acquisitore carica da quel commit le risorse dell’interfaccia e applica `bper-emulator/desktop/capture.patch` in una directory temporanea. In questo modo le correzioni di cattura restano isolate dagli esercizi del simulatore interattivo.

Dalla radice del repository, con Python, Pillow con supporto X11, NumPy, Playwright e Chromium installati. La versione di Chromium è nel manifest. Il generatore espone su loopback solo le risorse del simulatore e i fascicoli sintetici. Per la parte con browser reale usare un server X11 dedicato e isolato, 1364 × 1024, senza altri programmi, notifiche o dati personali. Impostare DISPLAY e XAUTHORITY per quel display, con CHROME_PATH se necessario. Il processo con `--headed` legge l’intero monitor. Gli altri processi usano viewport nativi senza acquisire il desktop della macchina.

```bash
python bper-emulator/desktop/capture.py work/desktop
python bper-emulator/desktop/capture.py work/desktop --headed
python -m tools.desktop_multiapp work/desktop
```

Per riprodurre le 420 aggiunte delle finestre piccole usare `python bper-emulator/desktop/capture.py work/aggiunte --after 4485`. Partendo dall’inventario di 4.485 immagini, `python -m tools.desktop_multiapp work/aggiunte --extend-planned` accetta solo le aggiunte previste dal piano e controlla la destinazione di ciascuna pratica. L’opzione `--extend-fit` rifiuta i lotti misti. Su un inventario già esteso usare il ricalcolo senza cartella di lavoro. Per la riproduzione storica delle 320 aggiunte precedenti usare la revisione `d6da08f` e `--after 4165`.

Il generatore scrive in un’area temporanea. `--shard 0/4` fino a `--shard 3/4` divide il lavoro headless. `--keys` e `--ids` limitano la riproduzione a singole viste o immagini. Il comando con cartella di lavoro richiede il piano completo e accetta solo una riproduzione identica, per evitare sovrascritture. Font, porta di loopback, browser e ambiente grafico possono cambiare i pixel.

Per ricalcolare l’audit e tutti gli indici a partire dai PNG esistenti basta `python -m tools.desktop_multiapp`. Il comando rilegge ogni PNG, verifica le impronte degli insiemi riservati, i gruppi, le etichette, la geometria e il piano. I [risultati per file](audit.jsonl) comprendono anche quattro riferimenti esterni di regressione in `tests/fixtures/desktop`. La [tracciabilità](tracciabilita.csv) associa ciascun ID alla sua origine e, per i 1.000 monitor già disponibili, a un analogo funzionale del piano. Le frecce dell’atlante rispettano i filtri. Il pulsante **Vedi analogo** apre la schermata corrispondente.

### Eccezioni storiche della serie v1

Nel primo lotto la verifica di robustezza distingue 40 B, 6 A, 24 terminali e 30 distrattori. Le 46 pratiche PEF erano in `emulator-shapes-train-v1/pratiche.csv` come addestramento. Questi monitor sono quindi una misura di robustezza su pratiche note. Per le 40 B il rettangolo a ±10 coincideva con i pixel nativi, mentre a ±35 sarebbe cambiato in 38 casi. Resta il rettangolo effettivo. Per 29 immagini lo strumento non esponeva il modello e si conserva `modello=null` insieme alle impronte di immagini e prompt. Queste eccezioni non si estendono a nuovi lotti. La [specifica di generazione](../../docs/schermate-sintetiche/prompt-nano-banana.md) disciplina le modalità.
