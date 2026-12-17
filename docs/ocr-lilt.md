# Lettura locale delle schermate con RapidOCR, OCRia-nano e LiLT

L'edge-agent distribuisce il rilevatore PP-OCRv6 small, il riconoscitore latino di **LlamaIndex OCRia-nano-1** riaddestrato sulle righe BPER e LiLT. Il percorso RapidOCR con LiLT resta disponibile come confronto offline. I nuovi dataset di entrambi i percorsi partono dagli screenshot nativi dell'emulatore, catturati a più dimensioni di finestra. [Comandi e dati](../src/training/README.md) · [Decisione sul corpus](adr/0044-corpus-emulatore-hd.md) · [Qualsiasi risoluzione e finestra](adr/0044-corpus-emulatore-hd.md#adr-0049)

## Che cosa riconosce ogni modello

| Operazione | Ingresso → uscita | Componente |
|---|---|---|
| Riconoscere la pagina BPER | Fotogramma inquadrato → variante di pagina o nessuna corrispondenza | `MLPageRouter` con DINOv3 ViT-S/16: la testa sulle patch dello schermo intero nomina la pagina degli scatti automatici ([ADR 0071](adr/0071-la-testa-decide-lo-scatto.md)); la testa a 448 px resta per gli scatti manuali che quella testa non nomina. Per [Gestione Fidi](adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0050) e per l’[Elenco](adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0065) il testo precisa la vista. |
| Trovare e leggere il testo | Immagine → righe con testo, confidenza e quattro vertici in pixel | RapidOCR A1 o A0, oppure rilevatore PP-OCRv6 small + lettore latino Nano riaddestrato. Il Nano originale completo via LiteParse è un confronto OCR separato. |
| Attribuire il testo ai campi | Parole e posizioni → ruolo per parola → valori dei 45 campi canonici | LiLT assegna i ruoli. `training.evaluation` ricostruisce i valori dalle parole osservate, anche per riga e colonna nelle tabelle. |

## Doppia lettura delle Note da Richiesta

Per i nuovi scatti della **vista 9** RapidOCR individua le righe. **OCRia-nano legge due volte lo stesso scatto**, prima sull’immagine ingrandita con contrasto e nitidezza regolati, poi sull’originale in scala di grigi. Nel [confronto a parità di ritagli](confronto-ocr-note.md) i riconoscitori RapidOCR Small e Medium hanno prodotto più errori sulle cifre di Nano.

1. **Individuare le righe.** Il rilevatore PP-OCRv6 Small lavora sull’immagine preparata. Se la finestra originale è larga almeno 2800 px, per questo scatto il limite del lato maggiore passa da 2000 a 4096 px. Al termine torna al valore precedente, anche in caso di errore. Vedi [EA-16](problemi-edge-agent.md#ea-16).
2. **Isolare il corpo.** Il [controllo del riquadro](adr/0064-doppia-lettura-nota.md#adr-0063) cerca titolo, riga dell’autore e bordo inferiore. Il lettore riporta le coordinate delle sole righe del corpo sull’originale in scala di grigi, arrotonda e applica il margine di due pixel alla nuova scala.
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

La prima colonna cerca una sottostringa identica per ciascun valore canonico `TRASCRITTO` lungo almeno quattro caratteri, a spazi normalizzati. La seconda valuta l'intero campo, assenze comprese, con `strict-v6-table-columns`. Il seme 0 del riconoscitore e il seme 7 di LiLT identificano la copia di lavoro per regola pre-registrata. Per la corsa del 01/12 (`h-x1.5-w1-s0` + LiLT combinato con `real_weight=4`, selezione epoca 50/50 su `val` reale e `val_synth`), tutti e tre i semi LiLT (`7`, `11`, `13`) raggiungono 142/146 (**97,3%**, 100% del tetto OCR, fidi **100%**) sul controllo reale e 92,5% / 92,3% / 92,6% sul controllo sintetico stratificato `val_synth` (15 pratiche mai viste, 319 schermate, 3.192 campi; baseline `model_5094c21c60b5febe` 83,5%, ablazione solo reale 82,3%; Scheda Privati da 39,9% a 92,7%, tooltip CONSAP da 58,3% a 100%, distrattore `Note a Istruttoria` da 6,7% a 93,3%, allucinazioni da 53 a 3). [Definizione del metro OCR](adr/0034-lightonocr-surya-oxr-rifiutati.md#adr-0036) · [Inventario e dettagli dei pesi](../models/README.md)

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
