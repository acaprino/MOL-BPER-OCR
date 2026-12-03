# Monitor schermo: ricerca dei modelli candidati

Data: 2026-12-02. Documento di sola ricerca: nessun modello è stato scaricato, installato o eseguito.
La scelta finale si fa misurando i finalisti (sezione 5) sulle stesse immagini; qui non c'è un vincitore.

Come sono stati verificati i dati:

- Licenza, accesso con modulo (gated), date, numero di parametri e dimensione dei file vengono dall'API pubblica di Hugging Face (`https://huggingface.co/api/models/<id>?blobs=true`) interrogata il 2026-12-02, e dalle schede dei modelli.
- I testi delle licenze sono stati letti nei repository ufficiali (URL accanto a ogni affermazione).
- I tempi su CPU vengono solo da fonti pubblicate. Nessun tempo è stato misurato o stimato qui. Dove non c'è una fonte è scritto "nessuna evidenza".
- "NON VERIFICATO" segna ciò che non ho potuto controllare su una fonte primaria.

## 1. Criteri di selezione

Criteri che eliminano un candidato:

1. **Licenza**: uso commerciale e redistribuzione dei pesi dentro lo zip consegnato. Licenze "research only", "non-commercial", GPL e AGPL eliminano il candidato.
2. **Un solo modello** per le tre risposte: dove si trova l'applicazione, quale applicazione, quale pagina. Serve quindi un'uscita con informazione spaziale (feature dense per patch, punti chiave con geometria, oppure riquadri). Un modello che dà solo un vettore globale non dice dove.
3. **Pochi esempi, nessun addestramento**: pagine e applicazioni nuove si aggiungono come immagini di riferimento.
4. **CPU a 4 core, offline**: un controllo leggero per fotogramma e una localizzazione completa ogni tanto. I modelli sopra circa 100 milioni di parametri e i modelli visione-linguaggio da miliardi di parametri sono fuori.

Criteri che ordinano i candidati rimasti:

5. Dimensione dei pesi rispetto agli 85 MB di oggi.
6. Nuove dipendenze. Già presenti in `requirements.txt`: `torch`, `torchvision`, `transformers`, `onnxruntime`, `opencv-python`. `timm` e `kornia` non ci sono.
7. Risoluzione e proporzioni libere: le finestre larghe o ridimensionate sono il punto debole di oggi.
8. Rifiuto degli schermi estranei: conta di più un criterio geometrico verificabile che una soglia su un coseno.
9. Evidenza pubblicata di tempi su CPU ed esportazione ONNX.
10. Maturità: data, manutenzione, numero di download.

## 2. Tabella comparativa

Legenda della colonna "Un modello per dove / app / pagina": **Sì** = una sola esecuzione dà informazione spaziale e identità, con pochi esempi e senza addestramento. Per i backbone "Sì" significa token per patch più un passo di confronto con i riferimenti scritto da noi: il modello non restituisce un riquadro. **Parziale** = ne copre una parte. **No** = risponde a un'altra domanda.

### A. Backbone visivi generali (vettore globale + feature dense)

| Candidato | Uscita | Un modello per dove / app / pagina | Repo, data | Parametri, peso, ingresso | Licenza codice / pesi, gated | CPU e ONNX | Esito |
|---|---|---|---|---|---|---|---|
| DINOv2 ViT-S/14 (oggi) | CLS + token per patch | Sì | `facebook/dinov2-small`, 2023-07 | 22,1 M, 88 MB, patch 14 | Apache-2.0 / Apache-2.0, non gated | 311 ms a 518 px su i7-12700H; ONNX pronto | Riferimento |
| DINOv2 ViT-S/14 con registri | CLS + 4 registri + patch | Sì | `facebook/dinov2-with-registers-small`, 2024-12 | 22,1 M, 88 MB, patch 14 | Apache-2.0 / Apache-2.0, non gated | 317 ms a 518 px su i7-12700H; ONNX pronto | Riferimento |
| DINOv3 ViT-S/16 | CLS + 4 registri + patch | Sì | `facebook/dinov3-vits16-pretrain-lvd1689m`, 2025-08 | 21,6 M, 86 MB, patch 16, posizioni RoPE | DINOv3 License / idem, **gated** (copie non gated su `timm` e `onnx-community`) | Nessuna misura diretta; stessa architettura: 17 ms a 256 px e 98 ms a 512 px su CPU iPhone 15 Pro; ONNX pronto | **Finalista** |
| DINOv3 ViT-S+/16 | come sopra | Sì | `facebook/dinov3-vits16plus-pretrain-lvd1689m`, 2025-08 | 28,7 M, 115 MB | DINOv3 License, gated | Nessuna evidenza | Variante del finalista |
| DINOv3 ConvNeXt-Tiny | mappe a 4 scale + vettore | Sì | `facebook/dinov3-convnext-tiny-pretrain-lvd1689m`, 2025-08 | 27,8 M, 111 MB | DINOv3 License, gated | Stessa architettura: 22 ms a 256 px e 82 ms a 512 px su CPU iPhone 15 Pro; ONNX pronto | Variante del finalista |
| Perception Encoder Spatial S/16 e T/16 | token per patch + vettore | Sì | `facebook/PE-Spatial-S16-512`, `-T16-512`, 2025-07 | 22,0 M / 88 MB e 5,7 M / 23 MB, 512 px | Apache-2.0 / Apache-2.0, non gated | Nessuna evidenza; ONNX NON VERIFICATO | **Finalista** |
| Perception Encoder Core | vettore globale allineato al testo | Parziale | `facebook/PE-Core-S16-384`, 2025-07 | file 349 MB; sola visione 95 MB su `timm` | Apache-2.0, non gated | Nessuna evidenza | Escluso |
| TIPS v1 S/14 | 2 CLS + token per patch | Sì | `google/tipsv1-s14`, su HF dal 2026-08 | 22 M visione + 34 M testo, 222 MB, 448 px | Apache-2.0 (scheda HF), non gated | Nessuna evidenza | Riserva |
| TIPS v2 | come sopra | Sì | `google/tipsv2-b14`, 2026-04 | il più piccolo è B/14: 196 M totali, 784 MB | Apache-2.0, non gated | Nessuna evidenza | Escluso (taglia) |
| SigLIP 2 | vettore globale + patch | Sì | `google/siglip2-base-patch16-naflex`, 2025-02 | il più piccolo è Base: 375 M totali, 1,5 GB | Apache-2.0, non gated | ViT-B/16: 120 ms a 224 px, 668 ms a 512 px su i7-12700H | Escluso (taglia) |
| C-RADIO v3 / v4 | vettore + feature dense | Sì | `nvidia/C-RADIOv3-B`, 2025-04; `nvidia/C-RADIOv4-SO400M`, 2026-01 | v3-B: 98 M, 393 MB; v4: da 431 M | NVIDIA Open Model License (commerciale), non gated | Nessuna evidenza | Escluso (taglia) |
| AM-RADIO, E-RADIO | come sopra | Sì | `nvidia/RADIO`, 2023-12 | da 98 M | NVIDIA Source Code License, **non commerciale** | — | Escluso (licenza) |
| OpenCLIP, TinyCLIP | vettore globale | Parziale | `laion/CLIP-ViT-B-32-laion2B-s34B-b79K`; `wkcn/TinyCLIP-ViT-8M-16-Text-3M-YFCC15M` | 151 M / 605 MB; 23 M / 94 MB | MIT / MIT, non gated | ViT-B/32 a 224 px: 41 ms su i7-12700H | Escluso |
| MobileCLIP, MobileCLIP2 | vettore globale | Parziale | `apple/MobileCLIP-S0`, 2024-03; `apple/MobileCLIP2-S0`, 2025-08 | file 216 MB e 300 MB | MIT / Apple ML Research Model, **solo ricerca** (vedi nota per la v1) | — | Escluso (licenza) |
| EUPE (Meta, 2026) | CLS + patch | Sì | `facebook/EUPE-ViT-S`, 2026-03 | ViT-T 6 M, ViT-S 21 M | FAIR Noncommercial Research License | ViT-T: 6,8 ms a 256 px su CPU iPhone 15 Pro | Escluso (licenza) |
| Franca | CLS + patch | Sì | GitHub `valeoai/Franca`, 2025-07 | il più piccolo è ViT-B/14, 86 M | Apache-2.0 / "Research-Only RAIL", non commerciale | — | Escluso (licenza) |

### B. Modelli specifici per interfacce e schermate

| Candidato | Uscita | Un modello per dove / app / pagina | Repo, data | Parametri, peso | Licenza, gated | CPU | Esito |
|---|---|---|---|---|---|---|---|
| OmniParser v1 / v2 | riquadri degli elementi cliccabili + didascalie | No | `microsoft/OmniParser`, 2024-10; `microsoft/OmniParser-v2.0`, 2025-02, aggiornato 2026-09 | rilevatore 41 MB (v3: 281 MB) + didascalie 1,08 GB | v3 e didascalie MIT; rilevatore originale AGPL-3.0; non gated | Solo GPU: 0,6 s per fotogramma su A100 | Escluso |
| UI-TARS | testo e azioni | No | `ByteDance-Seed/UI-TARS-2B-SFT`, 2025-01; `UI-TARS-1.5-7B`, 2025-04 | 2,4 miliardi / 9,8 GB; 8,3 miliardi | Apache-2.0 | Nessuna evidenza | Escluso |
| ShowUI | testo e coordinate | No | `showlab/ShowUI-2B`, 2024-11 | 4,4 GB | MIT | Nessuna evidenza | Escluso |
| OS-Atlas | testo e coordinate | No | `OS-Copilot/OS-Atlas-Base-4B`, 2024-11 | 4,1 miliardi | Apache-2.0 | Nessuna evidenza | Escluso |
| Altri modelli di grounding (GUI-Owl 1.5, GUI-Actor, UGround, Fara 1.5, Holo 1.5) | testo e coordinate | No | `mPLUG/GUI-Owl-1.5-2B-Instruct`, 2026-02; `microsoft/Fara1.5-4B`, 2026-07 | da 2,1 miliardi in su | MIT o Apache-2.0 (Holo 1.5: "other") | Nessuna evidenza | Escluso |
| Ferret-UI | testo e coordinate | No | GitHub `apple/ml-ferret`, 2024-10 | 3,4 miliardi (conversione di terzi) | Solo ricerca | — | Escluso |
| ScreenAI | testo | No | nessun peso ufficiale trovato | — | — | — | Escluso |
| Pix2Struct (schermate) | testo | No | `google/pix2struct-screen2words-base`, 2023-03 | 282 M, 1,13 GB | Apache-2.0 | Nessuna evidenza | Escluso |
| Florence-2 | testo e riquadri da comando testuale | No | `microsoft/Florence-2-base`, 2024-06 | 232 M, 463 MB | MIT | Nessuna evidenza | Escluso |
| Rilevatori di elementi (YOLO, RF-DETR) | riquadri di elementi | No | `macpaw-research/yolov11l-ui-elements-detection`, 2025-07; `racineai/UI-DETR-1`, 2025-09 | 51 MB; 535 MB | AGPL-3.0; MIT | Nessuna evidenza | Escluso |
| UIED | riquadri di elementi | No | GitHub `MulongXie/UIED`, fermo dal 2023 | nessun peso | Apache-2.0 | — | Escluso |
| Screen2Vec | vettore di una schermata | No | GitHub `tobyli/Screen2Vec`, 2020 | — | file LICENSE con testo Apache-2.0 | — | Escluso |
| BGE-VL-Screenshot | vettore per ricerca di documenti | Parziale | `BAAI/BGE-VL-Screenshot`, 2025-05 | 3,75 miliardi | MIT | — | Escluso |

### C. Rilevatori con pochi esempi e confronto di punti

| Candidato | Uscita | Un modello per dove / app / pagina | Repo, data | Parametri, peso | Licenza, gated | CPU e ONNX | Esito |
|---|---|---|---|---|---|---|---|
| XFeat (+ LighterGlue facoltativo) | punti chiave, descrittori a 64 dimensioni, corrispondenze | Sì | GitHub `verlab/accelerated_features`, 2024-04, ultimo push 2025-01 | pesi 6,2 MB (+ 10,8 MB) | Apache-2.0 / Apache-2.0 | 27,1 fotogrammi/s a 640×480 su i5-1135G7; ONNX ufficiale assente | **Finalista** |
| OpenCV classico: `matchTemplate`, ORB, AKAZE, SIFT | posizione, punti chiave, omografia | Sì | `opencv-python`, già in `requirements.txt` | nessun peso | Apache-2.0 (OpenCV), MIT (pacchetto) | ORB: 44,3 fotogrammi/s a 640×480 su i5-1135G7 | **Finalista** (controllo senza pesi) |
| LightGlue + DISK o ALIKED | corrispondenze | Sì | `ETH-CVG/lightglue_disk`, 2025-06 | 13,6 M, 54 MB + estrattore | Apache-2.0 (DISK), BSD-3 (ALIKED), non gated | LightGlue: 20 coppie/s con 512 punti su i7-10700K; DISK 1,2 fotogrammi/s su i5-1135G7 (ALIKED: nessuna evidenza); ONNX di terzi | Riserva |
| SuperPoint + LightGlue | corrispondenze | Sì | `ETH-CVG/lightglue_superpoint`, 2025-02 | 13,7 M, 55 MB | SuperPoint: solo ricerca non commerciale | SuperPoint 3,0 fotogrammi/s su i5-1135G7 | Escluso (licenza) |
| LoFTR, EfficientLoFTR | corrispondenze semi-dense | Sì | `zju-community/efficientloftr`, 2025-07 | 16,1 M, 64 MB | Vedi nota: licenza del repository cambiata | LoFTR: 0,06 coppie/s a 1200 px su i7-6700K | Escluso |
| RoMa, RoMa v2 | corrispondenze dense | Sì | GitHub `Parskatt/RoMa`, `Parskatt/RoMaV2` (2025-11) | backbone ViT-L | MIT + licenza del backbone | Nessuna evidenza | Escluso (costo) |
| MASt3R | corrispondenze dense, 3D | Sì | GitHub `naver/mast3r`, 2024-06 | ViT-L | CC BY-NC-SA 4.0 | — | Escluso (licenza) |
| OWLv2 (rilevamento guidato da immagine) | riquadri da un'immagine esempio | Parziale | `google/owlv2-base-patch16-ensemble`, 2023-10 | 155 M, 620 MB, ingresso 960×960 | Apache-2.0, non gated | Nessuna evidenza; ONNX di terzi | Escluso (taglia) |
| Grounding DINO | riquadri da testo | No | `IDEA-Research/grounding-dino-tiny`, 2023-09 | 172 M, 689 MB | Apache-2.0 | Nessuna evidenza | Escluso |
| YOLO-World | riquadri da testo | No | GitHub `AILab-CVC/YOLO-World` | — | GPL-3.0 | — | Escluso (licenza) |
| YOLOE | riquadri da testo o da esempio visivo | Parziale | GitHub `THU-MIG/yoloe`, 2025-03 | 71–107 MB | AGPL-3.0 | — | Escluso (licenza) |
| T-Rex2 | riquadri da esempio visivo | Parziale | GitHub `IDEA-Research/T-Rex` | nessun peso pubblico | IDEA License 1.0, solo ricerca; uso via API | — | Escluso |
| SAM 3 | maschere da testo o esempio | Parziale | `facebook/sam3`, 2025-11 | 860 M, 3,4 GB | "other", gated | — | Escluso |

### D. Alternativa senza modello

| Candidato | Uscita | Limite |
|---|---|---|
| Windows UI Automation (albero di accessibilità) | nomi e rettangoli esatti dei controlli | Non vede dentro una finestra di desktop remoto, che arriva come immagine. Utile solo come conferma quando l'applicazione gira in locale. |

## 3. Note per candidato

### Evidenza di tempi su CPU usata nella tabella

- **Tabella `timm` su CPU** (Intel i7-12700H, PyTorch 2.4, fp32, `torch.compile`, batch 1): ViT-S/16 a 224 px 37,4 ms, a 384 px 100,2 ms; ConvNeXt-Tiny a 224 px 37,5 ms, a 288 px 58,9 ms, a 384 px 93,1 ms; ViT-T/16 a 224 px 12,9 ms, a 384 px 37,2 ms; ViT-B/16 a 224 px 120 ms; DINOv2 ViT-S/14 a 518 px 311 ms (con registri 317 ms); DINOv2 ViT-B/14 a 518 px 950 ms; DINOv2 ViT-L/14 a 518 px 3284 ms. Fonte: https://github.com/huggingface/pytorch-image-models/blob/main/results/benchmark-infer-fp32-nchw-pt240-cpu-i7_12700h-dynamo.csv . Il file non dichiara il numero di thread e la macchina è diversa da quella di destinazione: i valori non si trasferiscono e servono solo a confrontare le architetture tra loro. Le righe ViT-S/16 e ConvNeXt-Tiny sono le architetture generiche, non i pesi DINOv3.
- **Tabella 11 dell'articolo EUPE** (CPU di iPhone 15 Pro, modelli esportati con ExecuTorch): ViT-S 17,1 ms a 256 px e 97,9 ms a 512 px; ConvNeXt-Tiny 22,4 ms e 82,4 ms; ViT-T 6,8 ms e 38,3 ms; ViT-B 55,2 ms e 305,2 ms. Fonte: https://arxiv.org/abs/2603.22387 . EUPE usa le architetture ViT e ConvNeXt di DINOv3 (lo indicano i nomi `timm`: https://huggingface.co/timm/vit_tiny_patch16_dinov3_qkvb.eupe_lvd1689m). Hardware diverso dal nostro: vale per il rapporto tra le architetture, non come previsione.
- **Figura 16(a) dell'articolo DINOv3** (costo di calcolo, non tempo): ViT-S 12 GFLOPs a 256 px e 63 a 512 px; ViT-S+ 16 e 79; ConvNeXt-Tiny 5 e 20. Fonte: https://arxiv.org/abs/2508.10104
- **Tabella 1 dell'articolo XFeat** (portatile Intel i5-1135G7, immagini 640×480, PyTorch senza ottimizzazioni): XFeat 27,1 fotogrammi/s, XFeat semi-denso 19,2, ORB 44,3, ALIKE 5,3, SuperPoint 3,0, DISK 1,2. **Tabella 6** (i7-6700K, immagini a 1200 px, coppie al secondo): XFeat semi-denso 1,33, LightGlue 0,31, LoFTR 0,06. Fonte: https://arxiv.org/abs/2404.19174
- **README di LightGlue**: 20 coppie/s con 512 punti chiave su Intel i7-10700K (solo il confronto, senza l'estrazione dei punti). Fonte: https://github.com/cvg/LightGlue#benchmark

Conteggio dei token di un ViT a patch 16 (sola aritmetica, non una misura): 1920×1080 dà 120×67 = 8040 token; 960×544 dà 60×34 = 2040; 768×432 dà 48×27 = 1296; 512×512 dà 1024. Il costo dell'attenzione cresce con il quadrato dei token.

Precisione del rettangolo con un backbone (sola aritmetica): la posizione è nota a passi di un token. Con un monitor da 1920 pixel ridotto a 960, un token a patch 16 copre 32 pixel di schermo; ridotto a 768 ne copre 40. Con il ConvNeXt (passo 32 sull'ultima mappa) sono 64 e 80 pixel. I confronti di punti (XFeat, OpenCV) restituiscono invece un'omografia in pixel. È la differenza principale tra i due meccanismi.

### A. Backbone visivi

**DINOv2 ViT-S/14 e variante con registri (riferimento).**
- Codice e pesi sotto Apache-2.0: https://github.com/facebookresearch/dinov2#license . Non gated: https://huggingface.co/facebook/dinov2-small , https://huggingface.co/facebook/dinov2-with-registers-small
- 22,06 milioni di parametri, file da 88 MB. Ultimo aggiornamento delle schede: 2023-09 e 2024-12. ONNX già esportato da terzi, anche quantizzato a 24 MB: https://huggingface.co/onnx-community/dinov2-small , https://huggingface.co/onnx-community/dinov2-with-registers-small
- La variante con registri è la stessa rete con 4 token in più, pensati per ripulire le feature per patch. È il confronto più economico con il modello di oggi.
- Va misurato insieme ai finalisti come linea di base, con lo stesso protocollo.

**DINOv3 ViT-S/16, ViT-S+/16, ConvNeXt-Tiny (finalista).**
- Schede: https://huggingface.co/facebook/dinov3-vits16-pretrain-lvd1689m , https://huggingface.co/facebook/dinov3-vits16plus-pretrain-lvd1689m , https://huggingface.co/facebook/dinov3-convnext-tiny-pretrain-lvd1689m . Parametri 21,6 M / 28,7 M / 27,8 M; file 86 / 115 / 111 MB. Creati il 2025-08-05/06, ultimo aggiornamento 2025-08-19. Copie `timm` del 2025-09-17, aggiornate il 2025-09-24. Il repository del codice ha push fino al 2026-11.
- **Licenza**: "DINOv3 License", testo in https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md . Concede uso, copia, distribuzione e opere derivate. Il testo non contiene la parola "commercial" e non ha una clausola non commerciale. Chi redistribuisce deve farlo alle stesse condizioni e allegare una copia della licenza (art. 1.b.i). Vieta usi militari, nucleari e soggetti a controlli sulle esportazioni (art. 1.b.v). Contiene manleva verso Meta (art. 5.b), risoluzione in caso di violazione (art. 6) e facoltà di Meta di modificare il testo (art. 8). Non è una licenza open source standard: serve una lettura legale prima di spedirla.
- **Gated**: i repository `facebook/` richiedono un modulo con nome, data di nascita, paese e affiliazione (campo `gated: manual` dell'API). Le copie `timm` non sono gated e dichiarano la stessa licenza: https://huggingface.co/timm/vit_small_patch16_dinov3.lvd1689m , https://huggingface.co/timm/convnext_tiny.dinov3_lvd1689m . Anche l'ONNX è pubblico: https://huggingface.co/onnx-community/dinov3-vits16-pretrain-lvd1689m-ONNX (86 MB, quantizzato 22 MB) e https://huggingface.co/onnx-community/dinov3-convnext-tiny-pretrain-lvd1689m-ONNX (111 MB, quantizzato 28 MB).
- Già supportato da `transformers` (`DINOv3ViTModel`, `DINOv3ConvNextModel`): https://github.com/huggingface/transformers/blob/main/docs/source/en/model_doc/dinov3.md . Nessuna dipendenza nuova.
- L'articolo riporta feature per patch stabili ad alta risoluzione (ViT-S+ stabile tra 896×512 e 3584×2048, figura 17) e posizioni RoPE, che accettano proporzioni libere: https://arxiv.org/abs/2508.10104 . Questo tocca direttamente il difetto delle finestre larghe.
- L'articolo dice anche che i dataset con molto testo sono difficili per i modelli auto-supervisionati (appendice B.4). Le nostre pagine si distinguono spesso per testo e per un tooltip: è il rischio principale.
- Il ConvNeXt-Tiny è convoluzionale: nessun costo quadratico nei token e quantizzazione più semplice (sezione 7.2 dell'articolo). La mappa finale ha passo 32 pixel, quindi una localizzazione più grossolana.
- Il ViT-L misurato a circa 33 s non dice nulla sul ViT-S: ha circa 14 volte i parametri e la risoluzione di quella prova non è nota qui. Il ViT-S/16 non è mai stato cronometrato.

**Perception Encoder Spatial S/16 e T/16 (finalista).**
- Schede: https://huggingface.co/facebook/PE-Spatial-S16-512 (file da 88 MB), https://huggingface.co/facebook/PE-Spatial-T16-512 (23 MB). Creati il 2025-07-01, ultimo aggiornamento 2025-07-12; ultimo push del repository del codice 2026-04. Copie `timm`: https://huggingface.co/timm/vit_pe_spatial_small_patch16_512.fb (21,98 M di parametri), https://huggingface.co/timm/vit_pe_spatial_tiny_patch16_512.fb (5,68 M).
- **Licenza**: Apache-2.0 per codice e pesi, non gated: https://github.com/facebookresearch/perception_models (badge "Model License: Apache 2.0"). Con TIPS v1 S/14 è uno dei due backbone recenti di questa taglia con licenza standard e senza modulo di accesso.
- Il README ufficiale descrive tutta la famiglia come addestrata con lo stesso pre-addestramento contrastivo immagine-testo e la variante "Spatial" come regolata per i compiti densi (rilevamento, profondità, inseguimento), dove dichiara di superare DINOv2. S/16 e T/16 sono distillati dal modello G e sono pubblicati dall'11 luglio 2025, con questi valori: segmentazione ADE20k 37,5 e 27,6 mIoU, inseguimento DAVIS 57,5 e 55,0. Fonte: https://github.com/facebookresearch/perception_models (README) . La scheda Hugging Face della variante Spatial riporta solo il testo generico della famiglia; l'articolo non è stato letto.
- Che l'origine immagine-testo aiuti sulle pagine che differiscono per scritte è un'ipotesi da misurare, non un fatto.
- **Rischi**: pochi download (161 e 174 sui repository ufficiali), quindi poca verifica da parte di terzi. La configurazione `timm` dichiara `fixed_input_size: true` a 512×512: va verificato se accetta ingressi rettangolari. La stessa configurazione riporta `"license": "custom"` mentre il tag del repository è `apache-2.0`: incoerenza da chiarire. Il caricamento richiede il codice `perception_models` oppure `timm` (dipendenza nuova, Python puro, Apache-2.0). Nessuna evidenza di tempi su CPU né di esportazione ONNX.

**TIPS v1 S/14 (riserva del finalista precedente).**
- Scheda: https://huggingface.co/google/tipsv1-s14 , creata e aggiornata il 2026-08-19 (articolo del 2025); ultimo push del repository 2026-08. 22 M di parametri per la visione e 34 M per il testo, file unico da 222 MB, risoluzione nativa 448, patch 14. Restituisce due token globali e i token per patch.
- Licenza: la scheda dichiara Apache 2.0. Il README del repository dice che il software è Apache 2.0 e "tutti gli altri materiali" CC-BY 4.0: https://github.com/google-deepmind/tips#license-and-disclaimer . Entrambe consentono uso commerciale e redistribuzione; quale delle due valga per i pesi è NON VERIFICATO.
- Si carica con `trust_remote_code=True`: il codice del modello va copiato nel pacchetto per l'uso offline. Nessuna evidenza di tempi su CPU.
- TIPS v2 (2026-04) parte dalla taglia B/14: https://huggingface.co/google/tipsv2-b14 (196 M di parametri totali, 784 MB).

**SigLIP 2.** Apache-2.0, non gated, variante NaFlex con proporzioni native: https://huggingface.co/google/siglip2-base-patch16-naflex . La taglia più piccola è Base: 375 M di parametri totali e 1,5 GB con la torre del testo. Un ViT-B/16 costa 120 ms a 224 px e 668 ms a 512 px sulla tabella `timm` (riga SigLIP v1, stessa taglia). Fuori per dimensione e costo.

**AM-RADIO e C-RADIO.** I modelli `RADIO` ed `E-RADIO` sono sotto NVIDIA Source Code License, non commerciale (art. 3.3): https://github.com/NVlabs/RADIO/blob/main/LICENSE . I modelli `C-RADIO` sono sotto NVIDIA Open Model License e il README li dichiara utilizzabili in prodotti commerciali: https://github.com/NVlabs/RADIO#licenses . Il più piccolo commerciale è C-RADIOv3-B con 98 M di parametri e 393 MB: https://huggingface.co/nvidia/C-RADIOv3-B . C-RADIOv4 (2026-01) esiste solo da 431 M in su: https://huggingface.co/nvidia/C-RADIOv4-SO400M . La scheda dice che sono ottimizzati per GPU NVIDIA. Il testo completo della Open Model License non è stato letto (PDF).

**OpenCLIP, TinyCLIP, MobileCLIP.** Danno soprattutto un vettore globale: rispondono a "quale pagina" su un ritaglio già trovato, non a "dove". TinyCLIP è MIT e piccolo (https://huggingface.co/wkcn/TinyCLIP-ViT-8M-16-Text-3M-YFCC15M , 23 M, 94 MB). Il repository MobileCLIP dichiara i pesi sotto "Apple Machine Learning Research Model License", che limita l'uso alla ricerca non commerciale ed esclude i prodotti: https://github.com/apple/ml-mobileclip/blob/main/LICENSE_MODELS . Lo stesso testo è il file LICENSE di https://huggingface.co/apple/MobileCLIP-S0 e il tag `apple-amlr` è su tutte le schede v1 e v2. La scheda di `apple/MobileCLIP-S2` cita però anche un nome diverso (`apple-ascl`) con un collegamento che oggi non esiste: per la v1 la licenza dei singoli file resta NON VERIFICATA oltre S0. L'esclusione regge comunque sull'uscita, che è il solo vettore globale.

**EUPE.** Famiglia Meta del marzo 2026, pensata per dispositivi con poca potenza, con ViT-T da 6 M di parametri: https://github.com/facebookresearch/EUPE . Licenza "FAIR Noncommercial Research License": https://github.com/facebookresearch/EUPE/blob/main/LICENSE.md . Sarebbe il candidato tecnico più adatto, ma la licenza vieta l'uso commerciale.

**Franca.** Codice Apache-2.0, pesi sotto licenza di sola ricerca ("Commercial use is therefore prohibited"): https://github.com/valeoai/Franca/blob/main/LICENSE_MODEL . Il più piccolo è ViT-B/14.

### B. Modelli per interfacce

Nessuno di questi risponde alle tre domande. Trovano o descrivono gli elementi dentro una schermata (pulsanti, icone, campi), oppure sono modelli visione-linguaggio da miliardi di parametri che producono testo. Non dicono "questa è l'applicazione X alla pagina Y" a partire da immagini di riferimento, e non girano in tempo utile su 4 core.

- **OmniParser v1 e v2**: https://huggingface.co/microsoft/OmniParser (2024-10), https://huggingface.co/microsoft/OmniParser-v2.0 . La scheda della v2 riporta 0,6 s per fotogramma su GPU A100. Dal luglio 2026 esiste un rilevatore con licenza MIT (`icon_detect_v3`, 281 MB); il rilevatore originale resta AGPL-3.0. Con il modello delle didascalie supera 1 GB.
- **UI-TARS, ShowUI, OS-Atlas, GUI-Owl 1.5, GUI-Actor, UGround, Fara 1.5, Holo 1.5**: tutti da 2 miliardi di parametri in su. Esempi: https://huggingface.co/ByteDance-Seed/UI-TARS-2B-SFT (2,44 miliardi, 9,8 GB), https://huggingface.co/showlab/ShowUI-2B , https://huggingface.co/OS-Copilot/OS-Atlas-Base-4B , https://huggingface.co/mPLUG/GUI-Owl-1.5-2B-Instruct , https://huggingface.co/microsoft/Fara1.5-4B
- **Ferret-UI**: il repository Apple dichiara codice e dati per sola ricerca: https://github.com/apple/ml-ferret . Su Hugging Face ci sono solo conversioni di terzi senza licenza dichiarata: https://huggingface.co/jadechoghari/Ferret-UI-Gemma2b
- **ScreenAI**: la ricerca sui repository `google` di Hugging Face non trova pesi ufficiali. Che non esistano altrove è NON VERIFICATO.
- **Pix2Struct**: https://huggingface.co/google/pix2struct-screen2words-base . Produce una descrizione testuale, 1,13 GB.
- **Florence-2**: https://huggingface.co/microsoft/Florence-2-base . Riquadri e testo guidati da comandi testuali; non accetta un'immagine di esempio.
- **Rilevatori di elementi**: https://huggingface.co/macpaw-research/yolov11l-ui-elements-detection (AGPL-3.0), https://huggingface.co/racineai/UI-DETR-1 (MIT, 535 MB, risoluzione 1600).
- **UIED**: https://github.com/MulongXie/UIED . Visione classica più un classificatore; la versione corrente usa un servizio OCR in rete, incompatibile con l'offline.
- **Screen2Vec**: https://github.com/tobyli/Screen2Vec . Calcola il vettore da testo, struttura e metadati delle schermate del dataset RICO, non dai soli pixel.
- **BGE-VL-Screenshot**: https://huggingface.co/BAAI/BGE-VL-Screenshot . Vettori di schermate per la ricerca di documenti, 3,75 miliardi di parametri.
- **Screen Recognition** (Apple): nessun peso pubblico trovato. NON VERIFICATO.

### C. Rilevatori e confronto di punti

**XFeat (finalista).**
- Repository: https://github.com/verlab/accelerated_features . Licenza Apache-2.0 per codice e pesi. Pesi nel repository: `xfeat.pt` 6,2 MB, `xfeat-lighterglue.pt` 10,8 MB. Dipende solo da `torch`.
- Estrae punti chiave e descrittori; il confronto con un'immagine di riferimento dà un'omografia, cioè il rettangolo esatto, anche con finestra coperta in parte o fuori schermo. Il numero di corrispondenze geometricamente coerenti dice quale riferimento (applicazione e pagina) è presente, e uno schermo estraneo non ne produce: è un criterio di rifiuto verificabile.
- I descrittori dei riferimenti si calcolano una volta. Per fotogramma si estrae una sola volta e si confronta con tutti i riferimenti.
- **Rischi**: addestrato su foto di luoghi e su immagini deformate, non su interfacce. Le interfacce hanno testo e griglie ripetute, che generano corrispondenze ambigue. Una pagina web che si ridispone quando la finestra cambia larghezza non è una copia rigida del riferimento: un'unica omografia non basta, servono più ancore (intestazione, menu laterale). Ultimo push del repository 2025-01-15. Esportazione ONNX ufficiale assente (il README la elenca tra i contributi desiderati); esistono conversioni di terzi, NON VERIFICATE.

**OpenCV classico (finalista, controllo senza pesi).**
- OpenCV è Apache-2.0: https://github.com/opencv/opencv/blob/4.x/LICENSE . Il pacchetto `opencv-python` è MIT e le ruote includono FFmpeg sotto LGPL 2.1: https://github.com/opencv/opencv-python#licensing . È già in `requirements.txt`, quindi nessuna dipendenza e nessun peso in più.
- `matchTemplate` su ancore fisse (logo, intestazione) dà posizione esatta a costo minimo ma non regge i cambi di scala. ORB, AKAZE e SIFT con RANSAC danno l'omografia come XFeat.
- **Rischi**: fragile con zoom del browser, scala del desktop remoto e compressione dell'immagine remota; stesso limite di XFeat sulle pagine che si ridispongono. La misura deve dire se un modello appreso serve davvero.

**LightGlue con DISK o ALIKED (riserva di XFeat).**
- LightGlue e i suoi pesi sono Apache-2.0; DISK è Apache-2.0; ALIKED è BSD-3: https://github.com/cvg/LightGlue#license , https://github.com/Shiaoming/ALIKED . Versione `transformers`: https://huggingface.co/ETH-CVG/lightglue_disk (13,6 M, 54 MB, richiede `kornia`; creata il 2025-06, aggiornata il 2026-04).
- Sono due reti (estrattore e confronto) e gli estrattori sono lenti su CPU: DISK 1,2 fotogrammi/s a 640×480; per ALIKED non c'è una misura, il suo predecessore ALIKE fa 5,3. Da provare solo se XFeat fallisce per qualità delle corrispondenze.

**SuperPoint + LightGlue.** I pesi SuperPoint sono per sola ricerca non commerciale: https://github.com/magicleap/SuperPointPretrainedNetwork/blob/master/LICENSE . La scheda lo conferma: https://huggingface.co/ETH-CVG/lightglue_superpoint

**LoFTR ed EfficientLoFTR.** LoFTR dipende da codice SuperGlue con licenza restrittiva (lo dice il suo README): https://github.com/zju3dv/LoFTR . EfficientLoFTR è marcato Apache-2.0 su Hugging Face (https://huggingface.co/zju-community/efficientloftr), ma il file LICENSE del repository ufficiale oggi è una "Project Registration License v1.0" che impone di registrare ogni uso in un progetto di un'organizzazione: https://github.com/zju3dv/EfficientLoFTR/blob/main/LICENSE . Le due fonti sono in conflitto. Tempi pubblicati solo su GPU.

**RoMa, RoMa v2, MASt3R.** RoMa usa un backbone DINOv2 ViT-L, RoMa v2 un DINOv3 ViT-L: https://github.com/Parskatt/RoMa , https://github.com/Parskatt/RoMaV2 . Troppo pesanti per 4 core. MASt3R è CC BY-NC-SA 4.0: https://github.com/naver/mast3r/blob/main/LICENSE

**OWLv2.** Unico rilevatore a licenza libera che accetta un'immagine come esempio (`image_guided_detection`): https://github.com/huggingface/transformers/blob/main/docs/source/en/model_doc/owlv2.md . Apache-2.0, 155 M di parametri, 620 MB, ingresso 960×960: https://huggingface.co/google/owlv2-base-patch16-ensemble . Nessuna evidenza di tempi su CPU. È pensato per oggetti in foto, non per distinguere due pagine quasi uguali.

**Grounding DINO, YOLO-World, YOLOE, T-Rex2, SAM 3.** Grounding DINO accetta solo testo: https://huggingface.co/IDEA-Research/grounding-dino-tiny . YOLO-World è GPL-3.0: https://github.com/AILab-CVC/YOLO-World . YOLOE accetta esempi visivi ma è AGPL-3.0: https://github.com/THU-MIG/yoloe . T-Rex2 non pubblica i pesi, si usa via API, e la sua licenza è per sola ricerca: https://github.com/IDEA-Research/T-Rex . SAM 3 è gated, 860 M di parametri: https://huggingface.co/facebook/sam3

### D. Windows UI Automation

Dà nomi e rettangoli esatti dei controlli senza alcun modello, ma solo per le applicazioni che girano sulla stessa macchina. Dentro una finestra di desktop remoto l'applicazione arriva come immagine. Questo limite è noto nella pratica; non ho trovato una pagina Microsoft che lo dichiari (NON VERIFICATO su fonte primaria). Panoramica: https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-msaa

## 4. Candidati esclusi e perché

Per licenza:

- **EUPE**: pesi per sola ricerca non commerciale.
- **MobileCLIP, MobileCLIP2**: pesi per sola ricerca.
- **AM-RADIO, E-RADIO**: licenza non commerciale.
- **Franca**: pesi per sola ricerca.
- **SuperPoint (+ LightGlue)**: SuperPoint per sola ricerca non commerciale.
- **MASt3R**: CC BY-NC-SA 4.0.
- **YOLO-World**: GPL-3.0. **YOLOE** e i rilevatori Ultralytics: AGPL-3.0.
- **T-Rex2**: nessun peso, solo API, licenza di ricerca.
- **Ferret-UI**: sola ricerca.
- **EfficientLoFTR**: licenza in conflitto tra le due fonti ufficiali. **LoFTR**: dipende da codice con licenza restrittiva.

Per taglia o costo su CPU:

- **SigLIP 2**: la taglia minima è un ViT-B con 1,5 GB di file.
- **C-RADIO v3 / v4**: licenza commerciale, ma da 98 M di parametri in su.
- **TIPS v2**: parte da B/14.
- **OWLv2**: 155 M di parametri a 960×960.
- **RoMa, RoMa v2**: backbone ViT-L.
- **SAM 3**: 860 M di parametri, gated.
- **UI-TARS, ShowUI, OS-Atlas, GUI-Owl, GUI-Actor, UGround, Fara, Holo, BGE-VL-Screenshot**: da 2 miliardi di parametri in su.

Perché rispondono a un'altra domanda:

- **OmniParser, rilevatori di elementi, UIED**: trovano gli elementi dentro la schermata, non l'applicazione né la pagina.
- **Pix2Struct, Florence-2, Grounding DINO**: producono testo o riquadri da comandi testuali, non confrontano con immagini di riferimento.
- **OpenCLIP, TinyCLIP, Perception Encoder Core**: solo vettore globale, non dicono dove.
- **Screen2Vec**: ha bisogno della struttura della schermata, non dei soli pixel.
- **ScreenAI, Screen Recognition**: nessun peso pubblico trovato.
- **Windows UI Automation**: non attraversa il desktop remoto.

## 5. Finalisti da misurare

I quattro finalisti coprono due meccanismi diversi: feature dense di un backbone (1 e 2) e corrispondenze di punti con verifica geometrica (3 e 4). Ognuno risponde alle tre domande con un solo modello o una sola libreria. Il DINOv2 ViT-S/14 di oggi, anche nella variante con registri, va misurato insieme come linea di base.

Insieme di prova comune, uguale per tutti:

- le immagini di riferimento delle 9 pagine, comprese le coppie che differiscono solo per un tooltip;
- fotogrammi a monitor intero con la finestra ridimensionata, larga, coperta in parte, in parte fuori schermo, dentro una finestra di desktop remoto (con scala e compressione);
- schermi estranei: altri siti nello stesso browser, altre applicazioni, desktop vuoto, un emulatore di terminale.

Misure comuni: falsi accettati sugli schermi estranei; schermate vere perse; errore del rettangolo in pixel; pagina corretta, con le coppie tooltip contate a parte; tempo del controllo per fotogramma e della localizzazione completa sulla CPU a 4 core di destinazione; memoria; megabyte aggiunti al pacchetto.

### Finalista 1: DINOv3 ViT-S/16 (variante: ConvNeXt-Tiny)

- **Perché**: stessa forma d'uso del modello di oggi, stessa taglia (86 MB), già supportato da `transformers`, ONNX pubblico. Feature dense dichiarate stabili su risoluzioni alte e proporzioni libere.
- **Da misurare**: tempo a più risoluzioni sul monitor intero ridotto (per esempio 768×432 e 960×544), in PyTorch e in ONNX Runtime, anche quantizzato; se le feature per patch localizzano la finestra senza la scansione a finestre scorrevoli; errore dei bordi del rettangolo in pixel di schermo, vista la quantizzazione a passi di un token; separazione delle coppie tooltip; margine tra pagine vere e schermi estranei. Per il ConvNeXt-Tiny: se il passo di 32 pixel basta per il rettangolo.
- **Può squalificarlo**: il parere legale sulla DINOv3 License (manleva, modifiche unilaterali, obbligo di allegarla); tempo della localizzazione oltre il limite accettabile; errore dei bordi troppo grande per ritagliare i campi alla risoluzione che la CPU regge; nessun miglioramento sulle coppie tooltip rispetto a DINOv2; schermi estranei accettati.

### Finalista 2: Perception Encoder Spatial S/16 (variante: T/16; riserva: TIPS v1 S/14)

- **Perché**: licenza Apache-2.0 senza modulo di accesso, stessa taglia del modello di oggi (88 MB) e una variante da 23 MB. Addestrato con testo, quindi potenzialmente più sensibile alle scritte.
- **Da misurare**: se accetta ingressi rettangolari o solo 512×512; qualità delle feature per patch su interfacce; le stesse misure del finalista 1; esportazione ONNX; costo della dipendenza `timm` o del codice `perception_models` nel pacchetto.
- **Può squalificarlo**: ingresso fisso quadrato che deforma le finestre larghe; errore dei bordi troppo grande, come per il finalista 1; feature dense peggiori di DINOv2 sulle interfacce; esportazione o caricamento offline non praticabili; incoerenza di licenza non chiarita. Se cade per uno di questi motivi, provare TIPS v1 S/14 con lo stesso protocollo.

### Finalista 3: XFeat (riserva: LightGlue con ALIKED o DISK)

- **Perché**: 6 MB, Apache-2.0, solo `torch`, l'unico candidato appreso con tempi pubblicati su una CPU da portatile. Dà il rettangolo esatto e un rifiuto basato sulla geometria.
- **Da misurare**: corrispondenze coerenti su pagine vere contro schermi estranei (deve esserci un vuoto netto); precisione del rettangolo con finestra coperta, fuori schermo e scalata dal desktop remoto; comportamento quando la pagina si ridispone al cambio di larghezza; quale risoluzione serve perché il testo piccolo produca punti utili e quanto costa; distinzione delle coppie tooltip dopo l'allineamento; tempo con tutti i riferimenti.
- **Può squalificarlo**: corrispondenze false sistematiche su testo e griglie (schermi estranei accettati); impossibilità di gestire le pagine che si ridispongono senza un numero ingestibile di riferimenti; tempo troppo alto alla risoluzione necessaria.

### Finalista 4: OpenCV classico (ORB, AKAZE o SIFT con RANSAC; `matchTemplate` su ancore)

- **Perché**: nessun peso, nessuna dipendenza nuova, costo minimo. È il controllo che dice se un modello appreso serve davvero per "dove".
- **Da misurare**: le stesse misure del finalista 3, più la tenuta a zoom del browser, scala e compressione del desktop remoto.
- **Può squalificarlo**: perdita delle schermate vere sotto scala o compressione; corrispondenze insufficienti su pagine con poco contenuto grafico.

Nota sul vincolo "un solo modello": per i finalisti 3 e 4 la distinzione delle coppie tooltip avviene confrontando la zona allineata con il riferimento. Se questo non bastasse e servisse un secondo modello, il vincolo sarebbe violato: va verificato nella misura.

## 6. Cosa non è stato possibile verificare

- **Tempi sulla CPU di destinazione**: nessuno. Tutti i tempi citati vengono da altre macchine (i7-12700H, i5-1135G7, i7-6700K, i7-10700K, CPU di iPhone 15 Pro). Per i pesi DINOv3, Perception Encoder, TIPS, C-RADIO e OWLv2 non ho trovato alcuna misura pubblicata su CPU.
- **Numero di thread** della tabella `timm` su CPU: non dichiarato nel file.
- **Qualità su schermate di interfacce**: nessuno dei backbone e nessuno dei confronti di punti ha risultati pubblicati su riconoscimento di pagine di applicazioni. Tutte le attese di qualità qui sono ipotesi.
- **DINOv3 License**: letta per intero, ma la compatibilità con la consegna al cliente richiede un parere legale. La scheda ufficiale del modello non è leggibile senza accesso; i dati vengono dall'API e dalle copie `timm`.
- **NVIDIA Open Model License**: testo completo non letto (PDF); l'uso commerciale è affermato dal README e dalle schede.
- **MobileCLIP v1**: licenza dei file oltre S0 (la scheda di S2 cita un nome e un collegamento diversi, oggi inesistenti).
- **TIPS**: quale licenza copra i pesi, Apache 2.0 (scheda) o CC-BY 4.0 (README).
- **Perception Encoder Spatial**: ingresso rettangolare, esportazione ONNX, e il campo `"license": "custom"` nella configurazione `timm`.
- **XFeat**: esportazioni ONNX di terzi; numero di parametri (noto solo il file da 6,2 MB).
- **EfficientLoFTR**: quale licenza valga per i pesi su Hugging Face dopo il cambio nel repository.
- **ScreenAI e Screen Recognition**: assenza di pesi pubblici fuori da Hugging Face.
- **Windows UI Automation e desktop remoto**: nessuna pagina Microsoft trovata che dichiari il limite.
- **Novità 2026**: cercate ordinando i modelli di Hugging Face per data e per download nelle categorie estrazione di feature e rilevamento senza addestramento. La ricerca non è esaustiva: un modello piccolo, recente e poco scaricato può essere sfuggito.
- **Tabelle A, B, C**: i download e le date sono quelli del 2026-12-02 e cambiano nel tempo.
