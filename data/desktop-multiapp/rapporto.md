# Revisione dei desktop per la testa DINOv3

[Apri l’atlante](indice.html) · [Dati quantitativi](rapporto.json) · [Matrice per vista](matrice.csv) · [Copertura multidimensionale](copertura.csv) · [Audit](audit.jsonl) · [Contratto](README.md)

**3.949 PNG unici** formano il dataset `desktop-multiapp`. Le 2.949 schermate ammesse al trainer provengono da 96 pratiche indipendenti. Comprendono 1.016 acquisizioni attese e 1.933 casi di mancata acquisizione. Le 749 scene pulite costituiscono il 53,3% del training. Fra le 516 acquisizioni attese nel training, 420 sono pulite, pari all’81,4%.

La base è il commit `872da74c2f77ebeea4c893a388fe65424578065f`. I 1.000 monitor iniziali conservano i byte, le assegnazioni di split e le informazioni di provenienza. Il consolidamento dei 3.949 monitor cambia i percorsi e gli ID senza ricampionare le immagini. Il registro conserva l’associazione con i nomi precedenti. Nessun fotogramma dei clienti è entrato nel dataset. Non sono stati prodotti embedding, pesi o metriche di accuratezza.

## Prima e dopo

| Indicatore | Prima della revisione | Ora |
|---|---:|---:|
| PNG complessivi | 1.000 | 3.949 |
| Risoluzioni complessive | 37 | 42 |
| Pratiche identificate | 94 | 190 |
| PNG ammessi al trainer | 800 | 2.949 |
| Addestramento | 399 | 1.405 |
| Validazione | 201 | 772 |
| Test interno del piano | 200 | 772 |
| Pratiche del piano | 48 | 96 |
| Acquisizioni attese nel piano | 284 | 1.016 |
| Mancate acquisizioni nel piano | 516 | 1.933 |
| Risoluzioni del piano | 11 | 11 |
| Nodi del grafo di riferimento | 81 | 81 |
| Viste del piano | 81 | 129 |

Il piano attuale esclude le 600 immagini di consultazione, le 200 del controllo precedente e le 200 di robustezza. La scelta mantiene indipendenti i 772 test interni e previene il riuso per il fit di osservazioni prive di misure affidabili. Le ripartizioni del [rapporto JSON](rapporto.json) distinguono inventario, usi ed esempi.

## Esame dei file precedenti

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

Il controllo precedente e la robustezza conservano 400 monitor congelati. I quattro riferimenti di regressione restano nella directory dei test. Fra i 600 record di consultazione, 316 hanno richiesto una rigenerazione per vista e 284 erano privi di segnali iniziali. Il [registro di tracciabilità](tracciabilita.csv) copre i 3.949 file e indica per i 1.000 precedenti un esempio analogo per funzione e, quando applicabile, split. Più immagini possono rimandare alla stessa configurazione. Il confronto non impiega pixel o fascicoli dei test per generare esempi di training.

Le 100 immagini create con strumenti generativi restano confinate alla robustezza. Comprendono 40 cornici con PEF nativa, 6 PEF ridisegnate, 24 terminali e 30 distrattori. Il bilancio iniziale era di 100 accettate e 45 scartate. Le 100 valutazioni individuali disponibili per le restanti immagini di robustezza sono conservate in `origine.decisione`.

## Composizione degli esempi del trainer

| Misura | Training | Validazione | Test | Totale |
|---|---:|---:|---:|---:|
| Pratiche | 48 | 24 | 24 | 96 |
| Pulite | 749 | 426 | 426 | 1.601 |
| Operative | 338 | 176 | 176 | 690 |
| Limite | 318 | 170 | 170 | 658 |
| Acquisizioni attese | 516 | 250 | 250 | 1.016 |
| Rifiuti attesi | 889 | 522 | 522 | 1.933 |
| PNG | 1.405 | 772 | 772 | 2.949 |

| Step PEF | Pulite train | Pulite val. | Pulite test | Acquisizioni complessive | Rifiuti geometrici |
|---|---:|---:|---:|---:|---:|
| 1 · Elenco | 48 | 24 | 24 | 113 | 7 |
| 2 · Data di creazione | 48 | 24 | 24 | 113 | 7 |
| 3 · Tooltip evidenza B | 19 | 9 | 9 | 54 | 7 |
| 4 · Soggetti | 48 | 24 | 24 | 118 | 7 |
| 5 · Fidi | 48 | 24 | 24 | 113 | 7 |
| 6 · Descrizione fido | 48 | 24 | 24 | 113 | 7 |
| 7 · Garanzia CONSAP | 17 | 7 | 7 | 48 | 7 |
| 8 · Ipoteca | 48 | 24 | 24 | 113 | 7 |
| 9 · Note | 96 | 48 | 48 | 231 | 14 |
| Totale | 420 | 208 | 208 | 1.016 | 70 |

Le viste 3 e 7 richiedono condizioni specifiche. Forzarle su ogni pratica produrrebbe esempi falsi. Tutte le coppie ammissibili hanno almeno una scena pulita. Le 96 note espanse pulite coincidono integralmente con i testi sintetici. Le 96 anteprime pulite sono segnalate come parziali. Lo scorrimento corretto dello step 2 evita la sovrapposizione della colonna fissa sulla data. Ogni acquisizione attesa contiene almeno un riscontro per tutti i campi richiesti dal relativo contratto.

| Classe della testa | Training | Validazione | Test |
|---|---:|---:|---:|
| elenco_pratiche | 142 | 69 | 69 |
| elenco_soggetti | 60 | 29 | 29 |
| gestione_fidi | 197 | 95 | 95 |
| note_da_richiesta | 117 | 57 | 57 |
| pef_altra | 220 | 132 | 132 |
| estraneo | 669 | 390 | 390 |

Le classi grezze hanno frequenze diverse. La quota di `estraneo` deriva anche da Q-Task, dai terminali e dagli strumenti operativi. Il campionamento per patch limita il rapporto massimo a 2 a 1 durante il fit e mantiene invariati i dati di valutazione. Non ci sono immagini replicate per aumentare il peso delle classi rare.

## Variazioni e fonti

- Il piano include 387 combinazioni vista-split e 2.856 celle osservate nella tabella multidimensionale, su 3.802 dell’intero inventario. I 129 stati derivano da 81 nodi e 48 varianti locali, compresi i negativi. L’obiettivo è la copertura delle condizioni ammissibili, senza imporre un prodotto cartesiano con combinazioni impossibili.
- Tra le 32 etichette applicative, incluse le superfici Desktop e Terminale, si contano 920 scene PEF 2.0, 547 PEF 3.0, 540 Q-Task, 135 FICS, 93 PriceLab e 33 DeskWorkflow. I nove terminali FICS, le schede anagrafiche, immobili e GEP hanno ruolo successivo. Word nel processo è una simulazione di estensione. Il catalogo separa tali casi dalle viste documentate.
- 1.481 schermate hanno un riferimento di pagina ai filmati, 826 una ricostruzione contestuale, 261 fonti documentali e 381 una simulazione. La distinzione riguarda la funzione rappresentata. I dati e i pixel di tutte le immagini sono sintetici.
- 917 finestre libere, 733 massimizzate, 424 con applicazioni dietro, 384 sovrapposte, 168 affiancate, 158 fuori monitor, 114 con Chromium e schede reali, 30 con pannello, 12 col contenitore di riferimento e 9 desktop vuoti. Fra le combinazioni, 795 includono più pratiche nella scena o nel portafoglio. Le barre applicazioni sono 2.149 e i dock 686.
- Zoom al 90%, 100% e 110% per 764, 1.470 e 715 immagini. Le 160 viste con spostamento orizzontale e le 93 con spostamento verticale sono conteggiate sul contenuto della finestra principale. Il rendering è nativo. Il ridimensionamento per confronto visivo riguarda solo i descrittori di audit.
- I negativi comprendono Word, Excel, lettori PDF, calcolatrice, ricerca web, posta, terminali e gestionali bancari simulati fuori processo. Per Home, Ricerca e altri stati PEF il motivo di mancata acquisizione resta distinto dal riconoscimento dell’applicativo.

## Integrità e limiti

Le impronte dei 3.949 PNG sono tutte distinte, anche dopo la decodifica in RGB. Il confronto visivo calcola il vicino più prossimo su tutto l’inventario, incluse quattro fixture, con distanza quadratica media RGB su descrittori 48 × 27. La soglia 6 segnala 413 schermate, 199 fra le precedenti e 214 fra le ammesse al trainer. Le pagine con lo stesso modello grafico o con tooltip diversi possono risultare molto simili. L’atlante riporta il vicino e la distanza. Le segnalazioni sono diagnostiche. L’audit finale registra 1.283 righe con almeno un segnale su 3.953, incluse le quattro fixture.

Sono annotati 187.527 campi e frammenti di testo, incluse le finestre secondarie. Il controllo di visibilità è geometrico e basato sul DOM. Le schermate di caricamento, i desktop vuoti e le finestre coperte possono avere un elenco vuoto. Nel registro storico i dati non più recuperabili sono nulli. Le simulazioni Office, desktop e applicazioni bancarie riproducono funzioni circoscritte. L’accuratezza su applicazioni reali resta da misurare.

Il controllo di isolamento comprende 198 profili sintetici locali, le pratiche del piano e quelle nelle tabelle secondarie. Sono stati esaminati generatori e contratti degli altri corpus dell’emulatore. Le raccolte remote Modal, incluse le 2.050 schermate di `emulator-hd-v1`, i corpus `emulator-shapes-*` e le correzioni `labels-7-8-v1`, erano prive di mount e credenziali in questo ambiente. I rispettivi PNG non sono stati verificati. La replica remota dichiarata è coperta solo tramite i 100 file locali. I dati reali riservati restano fuori dall’audit sintetico. Le verifiche di pubblicazione sono state eseguite durante la produzione dei dati. I test software attendono la CI del progetto.

Il catalogo operativo di 366 esercizi introdotto durante l’integrazione usa anche 96 numeri di pratica e NDG già rappresentati da soggetti diversi nelle catture. Le chiavi `schermo-*` isolano questi fascicoli. Gli esercizi operativi restano esclusi dal trainer. La copertura delle immagini riguarda la proiezione di 81 nodi e le 48 varianti del piano. I 104 nodi del registro operativo hanno un perimetro diverso.
