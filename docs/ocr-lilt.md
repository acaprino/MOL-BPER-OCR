# Lettura locale delle schermate con RapidOCR, OCRia-nano e LiLT

Manteniamo due percorsi offline per estrarre i campi BPER. Il primo usa RapidOCR per trovare e leggere le righe. Il secondo usa il rilevatore di RapidOCR e il riconoscitore latino di **LlamaIndex OCRia-nano-1**, riaddestrato sulle righe BPER. Ciascun percorso alimenta un LiLT addestrato sulla propria lettura. La scelta del candidato da distribuire è ancora aperta. [Comandi di preparazione e addestramento](../src/training/README.md)

## Che cosa riconosce ogni modello

| Operazione | Ingresso → uscita | Componente |
|---|---|---|
| Riconoscere la pagina BPER | Fotogramma inquadrato → variante di pagina o nessuna corrispondenza | Router dell'edge-agent, con DINOv2 in modalità `ml`. Nella cattura corrente l'estrazione dei campi passa al VLM. |
| Trovare e leggere il testo | Immagine → righe con testo, confidenza e quattro vertici in pixel | RapidOCR A1 o A0, oppure rilevatore PP-OCRv6 small + lettore latino Nano riaddestrato. Il Nano originale completo via LiteParse è un confronto OCR separato. |
| Attribuire il testo ai campi | Parole e posizioni → ruolo per parola → valori dei 45 campi canonici | LiLT assegna i ruoli. `training.evaluation` ricostruisce i valori dalle parole osservate, anche per riga e colonna nelle tabelle. |

## Risultati sul controllo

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

Il modello originario è `llamaindex/OCRia-nano-1`, pacchetto `ocria-nano@1.0.0`, misurato con LiteParse 2.21.2. Per il derivato si è riaddestrato il solo `rec_latin.onnx`, partendo dai pesi a 7 bit, per 25 epoche. I ritagli delle righe A1 hanno margine di 2 px, grigio ad altezza 32 px e larghezza moltiplicata per 1,5. La corsa corrente `h-x1.5-w1-s0` sul volume `ocria-nano-train` (SHA-256 `b3945f42182935bcf98f05ef910c6130eebb4bc3c3a4e64882221e4e9e010c47`, pipeline riproducibile in `tools/modal_synth_retrain.py`) unisce 2.797 ritagli reali di addestramento e 14.774 ritagli deduplicati del simulatore BPER aggiornato (`emu2`); le corse storiche `f-x1.5-s0` (`1891c1b890ae...`) e `g-x1.5-w1-s0` (`c3ca3e7cc306...`) restano sullo stesso volume. Il derivato conserva la licenza specifica di LlamaIndex. [Scheda e licenza dell'originale](https://huggingface.co/llamaindex/OCRia-nano-1)

Il repository conserva in `models/ocria-nano-rec/` il lettore ONNX, l'alfabeto, i metadati e la licenza. In `models/lilt/` conserva anche il LiLT abbinato al seme 0 con tokenizer, configurazione, etichette, metriche e manifest. I pesi `model.safetensors` da circa 1,1 GB sono versionati tramite Git LFS. Dopo il clone eseguire `git lfs install` e `git lfs pull`. Una copia della stessa corsa è sul volume Modal. [Inventario dei modelli e recupero dei pesi](../models/README.md)

Per i risultati dettagliati servono `outputs/synth-retrain-20261201/`, `outputs/ocria-nano-bench/PROVENIENZA.md`, i manifest e i report LiLT in `outputs/run-archivio-seed7/`, `outputs/ocria-nano-bench/lilt-A0/` e `outputs/ocria-nano-bench/pair-f/lilt-s{0,1,2}/`. Questi percorsi identificano i materiali locali delle corse, fuori da Git.

## Aggiornare e consegnare i due percorsi

| Cosa cambia | Lavoro sui due percorsi |
|---|---|
| Nuove pratiche revisionate o trascrizioni corrette | Aggiornare lo split per pratica. Leggere le nuove schermate con entrambi gli OCR, rigenerare gli esempi con le correzioni e riaddestrare ciascun LiLT sul proprio dataset. |
| Cambia il rilevatore, il riconoscitore di testo o il preprocessing di un percorso | Rigenerare la cache e il LiLT interessati. Se cambia un rilevatore condiviso aggiornare entrambe le coppie. Ripetere il confronto con le stesse schermate di controllo. |
| Cambiano le pagine del gestionale, il Navigatore o il contenuto di un tooltip | Rivedere catalogo e guida operativa. Nel replay misurare gli errori di pagina e le astensioni. Se cambiano anche testo o campi, aggiornare le etichette e ripetere la prova di lettura per entrambi i percorsi. |

1. **Fissare il confronto.** Usare gli stessi CSV e PNG di `data/dataset`, ruoli per pratica e versione del valutatore. Registrare commit, SHA-256 dei CSV e dei pesi, profilo CPU e istruzioni VNNI. Dichiarare prima della prova i semi e il criterio con cui si adotterà un candidato. Le schermate di test possono passare dall'OCR con `--include-test`. I valori del test servono una volta sola, a candidato congelato. [ADR 0035](adr/0035-ocr-delle-pratiche-di-test-permesso.md)
2. **Preparare una cache per lettura.** Per RapidOCR eseguire `training.ocr_runner` con A1 di riferimento e, per il confronto di latenza, A0. Il runner usa i pesi pubblicati da RapidOCR. Un aggiornamento del pacchetto, del rilevatore o del lettore richiede una nuova cache. Per l'ibrido, `tools/modal_synth_retrain.py` esegue cattura multi-geometria dal simulatore, riaddestramento del riconoscitore (`--stage train-rec`), lettura pair-OCR + sigillatura (`--stage ocr-dataset` / `--stage seal-from-cache`) e training LiLT su Modal (`--stage train-lilt`). Gli script storici restano in `outputs/ocria-nano-bench/scripts/`.
3. **Addestrare LiLT sulla rispettiva cache.** Costruire un dataset distinto con `training.dataset` (opzionalmente con `--extra-archive` e `--extra-ocr` per affiancare il simulatore con validazione separata `val_synth`), salvare `manifest.json` e `alignment_report.csv`, poi invocare `training.modal_train` o `tools/modal_synth_retrain.py` con le stesse impostazioni. Conservare separatamente cache, tokenizer, ordine delle classi, pesi LiLT e `download_manifest.json`. Il passaggio da un lettore all'altro con gli stessi pesi LiLT resta da verificare. [Comandi PowerShell](../src/training/README.md)
4. **Confrontare e passare la consegna.** Riportare per entrambi lettura esatta, campi strict e conteggi per gruppo, errori su identificativi, cifre e note, mediane per profilo sullo stesso host e risultati per seme. Annotare cosa cambia rispetto alla coppia precedente, indicare come recuperare i due modelli e mantenere l'identità della versione precedente. Restano da verificare la stabilità fra ulteriori semi LiLT, la resa dopo il preprocessing di cattura e il tempo end-to-end su PC/VDI. [Prove dinamiche con il simulatore](piano-prove-dinamiche-simulatore.md)
