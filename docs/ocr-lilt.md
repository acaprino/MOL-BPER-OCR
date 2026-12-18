# Lettura locale delle schermate con RapidOCR, OCRia-nano e LiLT

L'edge-agent distribuisce il rilevatore PP-OCRv6 small, il riconoscitore latino di **LlamaIndex OCRia-nano-1** riaddestrato sulle righe BPER e LiLT. Il percorso RapidOCR con LiLT resta disponibile come confronto offline. I nuovi dataset di entrambi i percorsi partono dagli screenshot nativi dell'emulatore, catturati a più dimensioni di finestra. [Comandi e dati](../src/training/README.md) · [Decisione sul corpus](adr/0044-corpus-emulatore-hd.md) · [Qualsiasi risoluzione e finestra](adr/0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)

## Che cosa riconosce ogni modello

| Operazione | Ingresso → uscita | Componente |
|---|---|---|
| Riconoscere la pagina BPER | Finestra o monitor → pagina e zona oppure astensione | La [testa sulle patch di DINOv3](adr/0071-la-testa-decide-lo-scatto.md) propone lo scatto automatico. Il localizzatore può inquadrare il manuale, dove la pagina è scelta dall’operatore. Il classificatore a 448 px resta per compatibilità. Il [testo di Elenco e Fidi](adr/0050-vista-gestione-fidi-letta-dal-testo.md) precisa la vista automatica. |
| Trovare e leggere il testo | Immagine → righe con testo, confidenza e quattro vertici in pixel | RapidOCR A1 o A0, oppure rilevatore PP-OCRv6 small + lettore latino Nano riaddestrato. Il Nano originale completo via LiteParse è un confronto OCR separato. |
| Attribuire il testo ai campi | Parole e posizioni → ruolo per parola → valori dei 45 campi canonici | LiLT assegna i ruoli. `training.evaluation` ricostruisce i valori dalle parole osservate, anche per riga e colonna nelle tabelle. |

## Beta PEF · lettura di elenchi, fidi e garanzie

Il codice del 18 dicembre 2026 distingue la lettura delle parole, la ricostruzione delle celle e la verifica dei collegamenti. Il [candidato LiLT P2](../models/pef-beta/lilt-layout-v2/README.md) resta separato da `models/lilt`. I controlli descritti qui sono nei sorgenti. La loro presenza nello ZIP Windows in uso presso MOL va verificata sulla versione consegnata.

| Passaggio | Controllo nel client | Riscontro in caso di dubbio |
|---|---|---|
| Rilevamento del testo | Su pagine larghe almeno 2800 px il [lettore offline](../src/edge-agent/offline_extraction.py) può alzare a 4096 px il limite del lato maggiore durante il rilevamento. Ripristina il limite dopo lo scatto. | Registrare separatamente dimensioni della finestra, zoom e dimensioni dell’immagine dopo i filtri. |
| Elenco Pratiche | Il [decoder](../src/training/evaluation.py) usa le intestazioni sopra la riga per distinguere i codici e le date. Una fase vuota in APP rimane un controllo separato. | Verificare che **Creazione** non provenga dalla data di assegnazione o dalla scadenza del fido. |
| Fidi proposti | L’OCR riprova a leggere il pulsante sotto l’intestazione del numero. Il decoder separa le sei celle della prima linea. Se rileva un codice illeggibile o ambiguo, lo segnala per verifica. | Ripetere la [prova con F2 sopra F1](manuale-utente.md#due-fidi-nella-stessa-pratica). Controllare anche la seconda parte del rapporto quando va a capo. |
| Descrizione della garanzia | Per la forma breve `457 - CONSAP DR BIS`, [verify_credit_tips](../src/edge-agent/text_views.py) richiede il fumetto completo e un unico collegamento visibile al fido della riga. Vale anche quando LiLT propone già il campo. | Se la prova del collegamento manca, il testo resta fuori da quella lettura. Controllare separatamente il valore consolidato da eventuali scatti precedenti. |
| Consolidamento | Il [consolidamento](../src/edge-agent/practice_consolidation.py) lega le sei celle e i tre tooltip della linea tramite numero del fido e rapporto. Occorre almeno un identificativo in comune e nessun conflitto. | Controllare quale linea è presente in **Dati estratti** e nell’Excel. Il tooltip BMB proviene dall’elenco ed è indipendente dalla linea di credito. |

### Come interpretare la validazione del candidato

Sulle 125 pagine native il candidato recupera 12 valori e mantiene i 932 corretti di P1. Sulle 37 pagine di Gestione Fidi rilette con i filtri del client mantiene **356 su 361**. I due gruppi si sovrappongono. Otto dei dodici recuperi riguardano la stessa garanzia in finestre diverse. I controlli del client recuperavano già sei descrizioni e lasciano vuoti due casi senza collegamento leggibile. Sul gruppo precedente si passa da 375 a 376 su 380.

Il [riscontro per campo e dimensione](../models/pef-beta/lilt-layout-v2/validation.json) riguarda la lettura. Per la verifica indipendente restano riservate otto pratiche. Il collaudo dalla cattura del monitor al file Excel richiede anche il [percorso sul dispositivo Windows](playbook-edge-agent.md#controlli-ripetibili-per-la-beta-pef).

## Doppia lettura delle Note da Richiesta

Per i nuovi scatti della **vista 9** RapidOCR individua le righe. **OCRia-nano legge due volte lo stesso scatto**, prima sull’immagine ingrandita con contrasto e nitidezza regolati, poi sull’originale in scala di grigi. Nel [confronto a parità di ritagli](confronto-ocr-note.md) i riconoscitori RapidOCR Small e Medium hanno prodotto più errori sulle cifre di Nano.

1. **Individuare le righe.** Il rilevatore PP-OCRv6 Small lavora sull’immagine preparata. Se la finestra originale è larga almeno 2800 px, per questo scatto il limite del lato maggiore passa da 2000 a 4096 px. Al termine torna al valore precedente, anche in caso di errore. Vedi [EA-16](problemi-edge-agent.md#ea-16).
2. **Isolare il corpo.** Il [controllo del riquadro](adr/0064-doppia-lettura-nota.md) cerca titolo, riga dell’autore e bordo inferiore. Il lettore riporta le coordinate delle sole righe del corpo sull’originale in scala di grigi, arrotonda e applica il margine di due pixel alla nuova scala.
3. **Confrontare i numeri per riga.** Il [lettore offline](../src/edge-agent/offline_extraction.py) confronta i gruppi nell’ordine di lettura. Contano il segno iniziale, i separatori `.`, `,` e `/` fra cifre e i suffissi `%` e `‰`. Gli spazi attorno alla punteggiatura sono tollerati. `12,50` e `1250` discordano, come `1 23` e `12 3`.

Se i gruppi coincidono, il candidato per `note_della_richiesta` viene dall’originale (`OFFLINE_OCR_NOTE`). Se divergono o una riga sparisce alla seconda lettura, il client scarta anche il candidato LiLT per quel campo e registra `_note_digit_conflict`. Il [flusso in Coda](05-workflows.md#esito-della-doppia-lettura-della-nota) richiede una nuova acquisizione.

**Limite misurato.** Nella [prova su 290 schermate di 14 pratiche sintetiche](confronto-ocr-note.md#verifica-del-client-con-doppia-lettura) il lettore ha fermato 13 note. Nelle 277 restituite tutte le 18.983 cifre coincidevano con il riferimento, ma 89 testi differivano anche ignorando gli spazi. I passaggi condividono modello e riquadri. Possono concordare su un errore o perdere entrambi la stessa riga. Prima dell’export resta necessario [confrontare la nota con PEF](manuale-utente.md#doppia-lettura-della-nota).

## Misure storiche dei modelli distribuiti

L’obiettivo per entrambe le coppie OCR + LiLT comprende due prove sullo stesso percorso operatore. Per il **riconoscimento della vista**, registrare la vista effettiva, quella attribuita e i casi di astensione su avanzamenti, ritorni e pagine esterne. Per la **lettura**, confrontare i 45 campi con le trascrizioni della medesima pratica. Oggi i risultati delle coppie qui sotto misurano la lettura. Il router operativo riconosce le pagine separatamente. Per attribuire una capacità di riconoscimento della pagina a una coppia OCR + LiLT serve un classificatore o un criterio di pagina basato sul suo output e una valutazione dedicata. [Protocollo di prova dinamica](piano-prove-dinamiche-simulatore.md)

Il confronto sul controllo reale usa le stesse **16 schermate di due pratiche di controllo**. Le 133 schermate delle 18 pratiche reali di addestramento (più, dal 01 dicembre 2026, le 2.047 schermate di 135 pratiche del simulatore BPER aggiornato) hanno alimentato i modelli. Il 02 dicembre 2026 il candidato congelato `h-x1.5-w1-s0` + `synth2_comb` seme 7 ha eseguito la prova cieca finale sulle **13 pratiche `test` reali** (ADR 0027): **90,3%** (491/544, F1 non-nota **0,913**, fidi **91,7%**) sui 65 fotogrammi da video originali contro **89,0%** (F1 non-nota 0,869, fidi 88,1%) della coppia precedente, e **93,7%** (816/871, F1 non-nota **0,994**, fidi **96,6%**) sugli screenshot puliti `1912×1012` generati dal simulatore con `--include-archive --include-test`. [Archivio e split](../data/README.md) · [Tabella completa di prova cieca](../models/README.md)

| Lettura | Valori presenti nel testo OCR, su 104 | Campi interi corretti con il proprio LiLT, su 146 |
|---|---:|---:|
| RapidOCR A1, rilevatore small e lettore medium | 96 | 139 (95,2%) |
| RapidOCR A0, rilevatore small e lettore small | 96 | 136 (93,2%) |
| Rilevatore RapidOCR + lettore Nano `f-x1.5-s0` (solo archivio reale, 26/11) | 97 | 138 (94,5%) |
| Stessa ricetta `f-x1.5`, semi 1 e 2 | 92 e 94 | 129 e 137 (88,4% e 93,8%) |
| Rilevatore RapidOCR + lettore Nano `g-x1.5-w1-s0` + `model_5094c21c60b5febe` (26/11) | 98 | 137 (93,8%) |
| **Rilevatore RapidOCR + lettore Nano `h-x1.5-w1-s0` + LiLT combinato seme 7 (01/12)** | **99** | **142 (97,3%)** |
| OCRia-nano-1 originale via LiteParse, fotogramma intero | 83 con VNNI, 68 senza | Non misurati |

La prima colonna cerca una sottostringa identica per ciascun valore canonico `TRASCRITTO` lungo almeno quattro caratteri, a spazi normalizzati. La seconda valuta l'intero campo, assenze comprese, con `strict-v6-table-columns`. Il seme 0 del riconoscitore e il seme 7 di LiLT identificano la copia di lavoro per regola pre-registrata. Per la corsa del 01/12 (`h-x1.5-w1-s0` + LiLT combinato con `real_weight=4`, selezione epoca 50/50 su `val` reale e `val_synth`), tutti e tre i semi LiLT (`7`, `11`, `13`) raggiungono 142/146 (**97,3%**, 100% del tetto OCR, fidi **100%**) sul controllo reale e 92,5% / 92,3% / 92,6% sul controllo sintetico stratificato `val_synth` (15 pratiche mai viste, 319 schermate, 3.192 campi; baseline `model_5094c21c60b5febe` 83,5%, ablazione solo reale 82,3%; Scheda Privati da 39,9% a 92,7%, tooltip CONSAP da 58,3% a 100%, distrattore `Note a Istruttoria` da 6,7% a 93,3%, allucinazioni da 53 a 3). [Definizione del metro OCR](adr/0036-screenvlm-rifiutato.md) · [Inventario e dettagli dei pesi](../models/README.md)

**Tempo del solo OCR.** Nello stesso pannello CPU senza VNNI, la mediana a 4 core sulle 149 schermate è 0,52 s per l'ibrido seme 0, 2,01 s per A0 e 0,53 s per Nano originale. A 2 core sulle 22 schermate campionate è rispettivamente 0,79, 3,61 e 0,66 s. Per A1 il pannello separato su 22 schermate misura 7,15 s a 4 core e 12,92 s a 2. La latenza di LiLT, cattura e consolidamento va misurata sulla macchina di destinazione.

## Modelli e provenienza

Le associazioni di riferimento si recuperano dal volume Modal `bper-lilt-spike`. Ogni `result.json` locale riporta `remote_model_dir` e il manifest di addestramento. `dataset_sha256` deve coincidere con `dataset_content_sha256` del dataset derivato dalla cache OCR corrispondente.

| Lettura riproducibile | Cache locale, relativa a `outputs/` | Directory LiLT sul volume |
|---|---|---|
| RapidOCR A1, prima cache 3.9.2, profilo `pc4` | `ocr-A1-archivio/cache.json` | `model_b47465bd4a400d65` |
| RapidOCR A0, versione 3.10.0 | `ocr-A0-A3-149/A0/run/cache.json` | `model_aa1d0d52a9061f9b` |
| PP-OCRv6 small + Nano `f-x1.5-s0` | `ocria-nano-bench/pair-f/cache-f-x1.5-s0.json` | `model_9042c85d680c6e41` |
| PP-OCRv6 small + Nano `g-x1.5-w1-s0` | `synth-retrain-20261201/ocr-real-g-x1.5-w1-s0.json` | `model_5094c21c60b5febe` |
| **PP-OCRv6 small + Nano `h-x1.5-w1-s0` (corrente, combinato)** | `synth-retrain-20261201/ocr-real-h-x1.5-w1-s0.json` | `synth2_comb-h-x1.5-w1-s0-rw4_s7_e4048510ae85` |

Il modello originario è `llamaindex/OCRia-nano-1`, pacchetto `ocria-nano@1.0.0`, misurato con LiteParse 2.21.2. Per il derivato si è riaddestrato il solo `rec_latin.onnx` per 25 epoche partendo dai pesi a 7 bit. I ritagli delle righe A1 hanno margine di 2 px, grigio ad altezza 32 px e larghezza moltiplicata per 1,5. La corsa distribuita `h-x1.5-w1-s0` sul volume `ocria-nano-train` ha SHA-256 `b3945f42182935bcf98f05ef910c6130eebb4bc3c3a4e64882221e4e9e010c47` e risale al protocollo precedente all'ADR 0044. Il derivato conserva la licenza specifica di LlamaIndex. [Scheda e licenza dell'originale](https://huggingface.co/llamaindex/OCRia-nano-1)

Il repository conserva in `models/ocria-nano-rec/` il lettore ONNX, l'alfabeto, i metadati e la licenza. In `models/lilt/` conserva anche il LiLT abbinato al seme 0 con tokenizer, configurazione, etichette, metriche e manifest. I pesi `model.safetensors` da circa 1,1 GB sono versionati tramite Git LFS. Dopo il clone eseguire `git lfs install` e `git lfs pull`. Una copia della stessa corsa è sul volume Modal. [Inventario dei modelli e recupero dei pesi](../models/README.md)

Per i risultati dettagliati servono `outputs/synth-retrain-20261201/`, `outputs/ocria-nano-bench/PROVENIENZA.md`, i manifest e i report LiLT in `outputs/run-archivio-seed7/`, `outputs/ocria-nano-bench/lilt-A0/` e `outputs/ocria-nano-bench/pair-f/lilt-s{0,1,2}/`. Questi percorsi identificano i materiali locali delle corse, fuori da Git.

## Aggiornare e consegnare i due percorsi

| Cosa cambia | Lavoro sui due percorsi |
|---|---|
| Nuove pratiche sintetiche o etichette corrette nell'emulatore | Versionare il corpus HD e assegnare ogni pratica a uno split. Leggere le nuove schermate con entrambi gli OCR e riaddestrare ciascun LiLT sulla propria cache. |
| Cambia il rilevatore, il riconoscitore di testo o il preprocessing di un percorso | Rigenerare la cache e il LiLT interessati. Se cambia un rilevatore condiviso aggiornare entrambe le coppie. Ripetere il confronto con le stesse schermate di controllo. |
| Cambiano le pagine del gestionale, il Navigatore o il contenuto di un tooltip | Rivedere catalogo e guida operativa. Nel replay misurare gli errori di pagina e le astensioni. Se cambiano anche testo o campi, aggiornare le etichette e ripetere la prova di lettura per entrambi i percorsi. |

1. **Fissare il confronto.** Usare la stessa versione del corpus HD dell'emulatore, gli stessi ruoli per pratica e la stessa versione del valutatore. Registrare commit, hash dei manifest e dei pesi, profilo CPU e istruzioni VNNI. I risultati del test si leggono a candidato congelato. [ADR 0044](adr/0044-corpus-emulatore-hd.md)
2. **Preparare una cache per lettura.** Per RapidOCR usare `training.modal_ocr --archive-dir` con il corpus HD. Per OCRia-nano usare `tools/modal_synth_retrain.py --stage ocr-dataset`. Ripetere la lettura quando cambia il rilevatore, il lettore o il preprocessing.
3. **Addestrare LiLT sulla rispettiva cache.** Costruire i bundle HD con `training.dataset` o con il runner Modal. Conservare separati cache, tokenizer, ordine delle classi e pesi di ogni coppia. [Comandi PowerShell](../src/training/README.md)
4. **Confrontare e passare la consegna.** Riportare per entrambi lettura esatta, campi strict e conteggi per gruppo, errori su identificativi, cifre e note, mediane per profilo sullo stesso host e risultati per seme. Annotare cosa cambia rispetto alla coppia precedente, indicare come recuperare i due modelli e mantenere l'identità della versione precedente. Restano da verificare la stabilità fra ulteriori semi LiLT, la resa dopo il preprocessing di cattura e il tempo end-to-end su PC/VDI. [Prove dinamiche con il simulatore](piano-prove-dinamiche-simulatore.md)

## Misure storiche del decoder

Il passaggio alla geometria Fidi non ha perso celle supervisionate su 574 valori di addestramento, 126 di controllo e 287 di altre pratiche. Le celle erano entro 0,61 altezze e tooltip o riga seguente da 1,18. Su nove pratiche due modelli passavano da 275 a 312 e da 307 a 340 campi esatti su 360. Fidi non vuoti 88/106 e 104/106. In validazione entrambi a 139/146 con G5 a 22/25 rispetto a 23/25 richiesti.

Con `strict-v6-table-columns`, sulle stesse predizioni del confronto successivo, Elenco e Soggetti hanno portato il risultato da 342 a 348 su 360, Soggetti 51/51. Restavano 12 errori OCR. Nessun campo supervisionato perso su 638, 126 e 287 valori dei tre gruppi. Le nove pratiche hanno guidato le regole e non costituiscono una misura indipendente. Le soglie in uso sono in [0028](adr/0028-tabelle-elenco-e-soggetti-lette-per-colonna.md).

## Alternative al lettore locale

### LightOnOCR, OXR e Surya, 22 novembre 2026

Solo due modelli sono stati provati; gli altri due sono stati scartati senza prova (surya_layout2 e
surya-ocr-2.5).

- **LightOnOCR-3-0.8B su CPU** (transformers, float32, circa 4,2 GB di RAM), una schermata da 2.054 token
  in ingresso: caricamento con download dei pesi 68 s, poi oltre 9 minuti di generazione senza
  terminare; la prova è stata interrotta. Due kernel (`causal_conv1d`, `flash-linear-attention`) giravano
  nella versione di riserva lenta, quindi il tempo è pessimistico. Il risultato del testo non c'è.
- **OXR-1.0-DFINE-layout su Modal** (CPU 4 thread, CrispEmbed alla revisione
  `893293336fd51c2d4c2086bd93b986c8b8a45624`, build portabile AVX2, pesi con SHA-256 verificato), nove
  schermate da circa 1913x1077:
  - 16-17 s a pagina (codificatore circa 16 s, decodificatore circa 0,6 s), contro 1,4-2,3 s che la
    documentazione di CrispEmbed dichiara per lo stesso modello su 4 thread. La causa dello scarto non
    è verificata.
  - Nessun riquadro `Table` in nessuna delle 18 letture. Di solito un solo `Picture` a tutta pagina; in
    `soggetti-01` e `note-01`, le due viste a occhio, anche il pannello dell'applicazione come `Picture`,
    la riga della data come `Text`, schede del browser e barra delle applicazioni come intestazione e
    piè di pagina. La tabella Elenco Soggetti e il blocco «Nota della richiesta» non sono stati trovati.
  - La seconda lettura di ogni schermata, incollata su una tela 1920x1080, non vale: le schermate erano
    già grandi quanto la tela e sono state tagliate. Vale solo la lettura «com'è».

- LightOnOCR: troppo lento su CPU per leggere le schermate qui, senza ONNX né tempi pubblicati.
- OXR: non trova le tabelle sulle schermate dell'applicazione (addestrato su documenti) ed è molto più
  lento di quanto dichiarato.
- Surya: non provato; le soglie della licenza (oltre 5 milioni di dollari di ricavi o di finanziamenti, o
  un prodotto che compete con quelli del licenziante, senza eccezione di ricerca per quest'ultimo caso)
  non sono state valutate per l'organizzazione che usa il progetto.
- OXR ha soglie proprie (uso commerciale libero solo sotto 2 milioni di dollari di ricavi e di
  finanziamenti, citazione obbligatoria in un servizio online): la licenza è stata riconosciuta dallo
  sviluppatore che ha chiesto la prova, per la sola prova, non per un uso.
#### Limite di indipendenza della prova

La prova ha letto una pratica di test, `51027430`, contro la regola allora vigente dell'ADR 0027, modificata il 24 novembre: LightOnOCR su `gestione-fidi-01`, OXR su tutte e nove le
schermate, caricate su Modal, e due immagini di risultato aperte. Nessun parametro di modello è stato
scelto su quella lettura, ma il suo esito ha pesato su questa decisione: chi legge la misura finale su
`51027430` deve saperlo. I file temporanei e la cache dei pesi sono stati cancellati; il caricamento su
Modal non è cancellabile dal progetto.


### ScreenVLM, 24 novembre 2026

Confronto storico prima della scelta di OCRia-nano. Modello `docling-project/ScreenVLM`, Apache 2.0, 316 milioni di parametri.

Revisione `78df0cc8498bbea1a03eb2816056fc0a76d2f63d` (`main`, checkpoint ScreenParse v2), zero-shot, fotogramma
intero, prompt e parametri della scheda del modello (`max_tokens` 6192, decodifica greedy), su Modal con
vLLM 0.34.0. Schermate: le 149 delle 20 pratiche di addestramento e di controllo; nessuna pratica di test.
Confronto: le letture RapidOCR A1 delle stesse schermate (`outputs/ocr-A1-archivio`, RapidOCR 3.9.2).

Metro: il valore rivisto (`TRASCRITTO`, con chiave canonica, almeno 4 caratteri, spazi normalizzati) compare
identico nel testo letto dalla schermata. Non usa l'allineatore.

| Tipo di valore | RapidOCR A1 | ScreenVLM v2 |
|---|---|---|
| ID (NDG, n. fido, rapporto) | 192/210 (91,4%) | 16/210 (7,6%) |
| Importi | 64/64 (100%) | 0/64 (0%) |
| Date | 99/106 (93,4%) | 23/106 (21,7%) |
| Nomi e ruoli | 241/276 (87,3%) | 11/276 (4,0%) |
| Note e tooltip | 86/115 (74,8%) | 0/115 (0%) |
| Altri | 88/120 (73,3%) | 0/120 (0%) |
| Tutti | 770/891 (86,4%) | 50/891 (5,6%) |

- Con l'allineatore del progetto (`build_dataset`, `exact_text`) RapidOCR A1 dà 1052/1119 (94,0%). Lo stesso
  punteggio per ScreenVLM è stato interrotto prima della fine.
- 51 schermate su 149 non terminano la generazione e arrivano al limite di 6192 token.
- Il testo viene anche inventato: su `51185037/note-01` importi inesistenti ripetuti («Fase 5: 1.000€ -
  1.000€ - 1.000€») al posto della nota; su `51350695/soggetti-01` 5 elementi («Previous Next», «Lista de
  desejos: 0») contro i 103 di RapidOCR.
- Le 9 schermate da 846x677 della pratica `51350695`, dove il pannello riempie il fotogramma, danno 0/64
  contro 56/64 di RapidOCR.
- Tempi: con vLLM 50 schermate in 70-85 s su una L4; con `transformers` circa 25 s a schermata, perché
  `generation_config.json` del modello ha `use_cache: false`. L'attesa di un container GPU è stata di 11-16
  minuti a lancio.

Dal paper (arXiv 2602.14276): ScreenParse è fatto di pagine web renderizzate, le metriche sono tutte di
localizzazione (PageIoU, Recall@50, mAP@50) e la trascrizione del testo non è misurata; su ScreenSpot il
Recall@50 scende da 0,557 (web) a 0,222 (PC).

#### Limiti della prova

- **Il controllo positivo non c'è.** Quattro pagine di ScreenParse lette con lo stesso percorso vLLM erano
  state lanciate per verificare il setup e sono state interrotte prima del risultato. Il 5,6% misura questa
  condizione (zero-shot, fotogramma intero, ricetta della scheda con vLLM 0.34.0 e `transformers` 5.24.0,
  mentre il checkpoint è stato scritto con la 4.55.2); non esclude un errore di setup e non è il tetto del
  modello.
- **Non provati:** il ritaglio sul solo pannello dell'applicazione (i ritagli sono pronti, non letti), la
  lettura a riquadri, il checkpoint `v1`, l'addestramento sulle nostre schermate.
- `transformers` e vLLM hanno dato output diversi sulla stessa schermata con decodifica greedy
  (`51185037/soggetti-01`: 843 token con fine-testo contro 6192 al limite).

