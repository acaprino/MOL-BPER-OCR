# Modelli riaddestrati

## Teste DINOv3 del 17 dicembre 2026

I file in [desktop-multiapp](desktop-multiapp/) sono candidati sperimentali e rimangono fuori dal pacchetto del client. La testa attiva è ancora [screen-head.json](../src/edge-agent/assets/templates/bper/screen-head.json), impronta `7f0730d5…`. Il [confronto](../docs/riconoscimento-schermo-intero.md#prova-desktop-multiapp-del-17-dicembre-2026) motiva la decisione. Le [misure](desktop-multiapp/metrics.json) includono le impronte complete, i risultati per forma di finestra, le soglie e la prova sul monitor Linux.

| File | Uso |
|---|---|
| [screen-head-lineare.json](desktop-multiapp/screen-head-lineare.json) | Classificazione globale. Scelta dalla regola di validazione, senza coordinate per lo scatto. |
| [screen-head-patch.json](desktop-multiapp/screen-head-patch.json) | Classificazione e riquadro. Compatibile con `live_linux.py --head`, peggiora sul test di robustezza. |

Qui sono documentati i modelli locali e i checkpoint riaddestrati. A ogni nuovo candidato si
sostituiscono i file e si aggiorna questa pagina. Lo storico delle corse di estrazione è in
`outputs/ocria-nano-bench/PROVENIENZA.md`, in `outputs/synth-retrain-20261201/` (cartelle non versionate) e
sui volumi Modal.

Il router e la lettura dei campi distribuiti sono misurati per forma di finestra, come richiede
l'[ADR 0049](../docs/adr/0044-corpus-emulatore-hd.md#adr-0049). Il router con la
testa a 448 px supera il 97 % in ogni forma e fascia sul lotto di test ([ADR 0050](../docs/adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0050));
la lettura dei campi regge fino a circa 2800 px di larghezza e poi cala. I risultati per forma e per
fascia sono nelle sezioni Verifica dei due ADR.

## `dinov3/` — riconoscimento delle schermate PEF

L’edge agent usa DINOv3 ViT-S/16 con una testa lineare a 448 px addestrata su `emulator-shapes-train-v1`, le pratiche di addestramento catturate a molte dimensioni di finestra. La stessa rete fornisce i token spaziali per localizzare la finestra e riconoscere le viste parziali; quei riferimenti vengono ancora dal corpus HD. Testa e riferimenti sono in `src/edge-agent/assets/templates/bper/dinov3-router.json`, scritto da `tools/modal_train_shape_router.py::promote` ([ADR 0050](../docs/adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0050)). La testa a 224 px addestrata sul solo corpus HD, distribuita fino al 5 dicembre 2026, falliva fuori da 1912 × 1012 ([ADR 0044](../docs/adr/0044-corpus-emulatore-hd.md), [ADR 0049](../docs/adr/0044-corpus-emulatore-hd.md#adr-0049)).

**Testa dello schermo.** Dalla stessa passata di DINOv3 sullo schermo intero, una testa sulle patch (`src/edge-agent/assets/templates/bper/screen-head.json`, SHA-256 `7f0730d5…`, scritta da `tools/train_screen_head.py`) dice se lo schermo mostra il processo, quale pagina e dove ([ADR 0070](../docs/adr/0071-la-testa-decide-lo-scatto.md#adr-0070)). Dal 16 dicembre 2026 decide lo scatto automatico ([ADR 0071](../docs/adr/0071-la-testa-decide-lo-scatto.md)): un pacchetto senza una testa valida non acquisisce nulla da solo. Guida: [Riconoscere lo schermo intero](../docs/riconoscimento-schermo-intero.md).

Il localizzatore inquadra gli scatti manuali che la testa dello schermo non nomina (la pagina la sceglie l’operatore); la testa lineare a 448 px e il localizzatore nominano e inquadrano la pagina solo nei router che non dichiarano quella testa. La vista di Gestione Fidi (da 5 a 8) la legge il testo del tooltip, quella dell’Elenco (da 1 a 3) l’intestazione della tabella e il tooltip Evidenze ([ADR 0065](../docs/adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0065)). Le viste 7 e 8 dei corpus catturati prima del 4 dicembre 2026 seguono la riga della garanzia e non il testo, quindi la testa non le distingue in modo affidabile e il desktop non glielo chiede. [Dettagli](../src/training/README.md#etichette-7-e-8-dei-corpus-catturati-prima-del-4-dicembre-2026)

**Misura.** Sul lotto di test, letto una volta il 5 dicembre 2026, ogni forma e fascia supera il 97 % (724 viste su 733), senza pagine accettate per errore. Una schermata di un solo colore (vuota o in caricamento) non arriva alla testa. Su monitor composti, una finestra annidata in un desktop remoto viene localizzata e letta da sola. Numeri e limiti sono nell'ADR 0050.

Per preparare una copia locale dei pesi del backbone e della relativa licenza:

```powershell
python tools/bundle_dinov3.py --download models/dinov3
```

La preparazione scarica la revisione fissata e verifica il SHA-256. `build_exe.bat` usa la copia locale e include la licenza. L'app legge i pesi da `models/dinov3/model.safetensors` anche se `TORCH_HOME` punta altrove.

## `ocria-nano-rec/` — riconoscitore di testo

| File | Cos'è |
|---|---|
| `rec_latin.onnx` | il riconoscitore latino di OCRia-nano-1 riaddestrato sulle righe delle schermate BPER |
| `rec_latin.charset.json` | l'alfabeto del modello, non modificato: l'uscita `ids` vale posizione + 1, lo 0 è il vuoto |
| `meta.json` | corsa, seme, epoche, allargamento della riga e dati usati in addestramento |
| `LICENSE` | OCRia-nano-1 Model License, che accompagna ogni copia e ogni derivato |

- **Origine:** `llamaindex/OCRia-nano-1`, pacchetto `ocria-nano@1.0.0`, file `rec_latin.onnx`.
- **Modifiche (file cambiato rispetto all'originale):** pesi portati a 7 bit (interi dimezzati, scale
  raddoppiate) e poi riaddestrati; grafo e alfabeto invariati. A 7 bit il file legge uguale su ogni CPU, con o
  senza istruzioni VNNI.
- **Corsa corrente:** `h-x1.5-w1-s0` del volume Modal `ocria-nano-train`, 2026-12-01, SHA-256
  `b3945f42182935bcf98f05ef910c6130eebb4bc3c3a4e64882221e4e9e010c47`. Addestrata su 2.797 ritagli delle
  pratiche reali di addestramento più 14.774 righe deduplicate dell'emulatore BPER aggiornato (`emu2`, 135
  pratiche sintetiche, 2.047 schermate in geometria `wide`, `reference` e `Scheda Privati`), 25 epoche,
  `real_weight=1`. Versione precedente: `g-x1.5-w1-s0` (2026-11-26, SHA-256
  `c3ca3e7cc306e7667aef6c0261cfd711b42a01646e980402eb1547c65cc88096`).
- **Come si usa:** si ritaglia ogni riquadro del rilevatore di RapidOCR con 2 px di margine, lo si porta in grigio
  ad altezza 32 px con larghezza `larghezza × 32 / altezza × 1,5`, valori `x / 127,5 − 1`, riempimento bianco fino
  a un multiplo di 128 px. Il modello restituisce un simbolo ogni 4 px: si tolgono i vuoti e le ripetizioni.
  Il codice di riferimento è in `tools/modal_synth_retrain.py` (`read_pair_shard`) e
  `outputs/ocria-nano-bench/scripts/pair_modal.py` (`read`).
- **Licenza:** è un derivato e resta sotto la OCRia-nano-1 Model License, con le sue soglie d'uso.

## `lilt/` — assegnazione dei campi

Il modello LiLT addestrato sulla lettura «rilevatore di RapidOCR + `ocria-nano-rec` (`h-x1.5-w1-s0`)», corsa
`synth2_comb-h-x1.5-w1-s0-rw4_s7_e4048510ae85` del volume Modal `bper-lilt-spike` (2026-12-01, seme 7,
`real_weight=4`, `variants=2`, `synth_variants=0`, `best_epoch=4`, dataset combinato
`89b2feb12136e8a40c271231424cc70170ff496cb50619a8fdc2958c9da62bf4`: 18 pratiche reali + 135 sintetiche in
`train`, 19.070 campi supervisionati e 0 campi scoperti su 45; selezione epoca 50/50 su controllo reale `val` +
15 pratiche sintetiche stratificate `val_synth`). Versione precedente: `model_5094c21c60b5febe` (solo archivio
reale su `g-x1.5-w1-s0`).

`model.safetensors` pesa 1,1 GB (SHA-256 `30ccba87993f22b5f9df663a63210dc844c9fe40b51b67c8d4d1e390d921bf14`) ed è
versionato con Git LFS (`.gitattributes`: `models/**/*.safetensors`): dopo un clone serve `git lfs install` una
volta, poi `git lfs pull`. Ogni versione nuova occupa altri 1,1 GB della quota LFS del repository remoto. La copia
originale resta sul volume Modal:

```
python -m modal volume get bper-lilt-spike synth2_comb-h-x1.5-w1-s0-rw4_s7_e4048510ae85/model.safetensors models/lilt/model.safetensors
```

## Misure della versione corrente

Pratiche di controllo reali dell'archivio (`val`: 2 pratiche, 16 schermate, 146 campi; le 13 pratiche di test non
sono state misurate):

| Catena | Campi giusti (`val` reale) | Campi di credito | Lettura di una schermata, 4 core |
|---|---|---|---|
| RapidOCR A1 + LiLT | 95,2% (139/146) | 90,0% | circa 7 s |
| RapidOCR A0 + LiLT | 93,2% (136/146) | 86,7% | 2,0 s |
| Precedente `g-x1.5-w1-s0` + `model_5094c21c60b5febe` | 93,8% (137/146) | 100% | 0,52 s |
| **Corrente `h-x1.5-w1-s0` + `synth2_comb` seme 7** | **97,3% (142/146)** | **100% (30/30)** | ~0,52 s |

Sul controllo reale `h-x1.5-w1-s0` legge 99/104 valori `TRASCRITTO` ≥ 4 caratteri (vs 98/104 di `g-s0` e 96/104 di
A1) e mette a disposizione 142/146 campi interi (`97,3%`): LiLT raggiunge il 100% del tetto OCR su tutti e tre i
semi combinati (`s7`, `s11`, `s13`: 142/146) e sull'ablazione solo reale (`synth2_realonly-h-x1.5-w1-s0_s7_38e2bbc5aa17`:
142/146). Il seme 0 del riconoscitore e il seme 7 di LiLT entrano per regola fissata prima delle misure, non per
scelta sul punteggio.

Controllo sintetico stratificato (`val_synth`: 15 pratiche mai viste né dal riconoscitore né da LiLT, 319 schermate,
3.192 campi — copre tutti i 45 campi inclusi i 13 di Scheda Privati, i 2 tooltip CONSAP e i distrattori `Note a
Istruttoria` ed evidenze non-`B`, tutti letti con `h-x1.5-w1-s0`, tetto OCR 2.948/3.192 = 92,4%):

| Modello LiLT (su OCR `h-x1.5-w1-s0`) | Totale `val_synth` | Scheda Privati (288) | CONSAP (24) | `tooltip_bmb` (15) | Distrattore `Note a Istruttoria` (15) | Allucinazioni |
|---|---:|---:|---:|---:|---:|---:|
| Precedente `model_5094c21c60b5febe` | 83,5% (2.666/3.192) | 39,9% | 58,3% | 73,3% | 6,7% (14 alluc.) | 53 |
| Ablazione solo reale (`synth2_realonly` s7) | 82,3% (2.628/3.192) | 20,1% | 62,5% | 80,0% | 0,0% (15 alluc.) | 55 |
| **Corrente `synth2_comb` seme 7** | **92,5% (2.951/3.192)** | **92,7%** | **100%** | **100%** | **93,3% (1 alluc.)** | **3** |
| Varianza semi `s11` / `s13` | 92,3% / 92,6% | 93,1% / 93,1% | 100% / 100% | 100% / 100% | 93,3% / 100% | 3 / 2 |

### Prova cieca finale sulle 13 pratiche `test` reali (2026-12-02, candidato congelato, ADR 0027)

Eseguita una sola volta dopo il congelamento del candidato `h-x1.5-w1-s0` + `synth2_comb` seme 7, sia sui 65
fotogrammi originali da video con campi valutabili (`data/dataset`, 544 campi) sia sugli screenshot nuovi puliti
generati dal simulatore con `--include-archive --include-test` (`arch-*`, 159 schermate: 871 campi `wide`
1912×1012 + 657 `reference` 842×617, misurando i soli campi `stated` + distrattori):

| Condizione (13 pratiche `test` reali) | Stack precedente (`g-s0` + `model_5094c21c60b5febe`) | Ablazione solo reale (`h-s0` + `realonly` s7) | **Candidato promosso (`h-s0` + `synth2_comb` s7)** |
|---|---:|---:|---:|
| **Originali da video** (544 campi, tetto OCR 91,2%) | 89,0% (484/544) · F1 non-nota 0,869 · fidi 88,1% | 89,2% (485/544) · F1 non-nota 0,873 · fidi 89,9% | **90,3% (491/544) · F1 non-nota 0,913 · fidi 91,7%** |
| **Simulatore pulito `wide` 1912×1012** (871 campi) | 92,4% (805/871) · 14 alluc. *(su OCR `h-s0`)* | 92,5% (806/871) · 15 alluc. | **93,7% (816/871) · F1 non-nota 0,994 · fidi 96,6% · 9 alluc.** |
| **Simulatore pulito `reference` 842×617** (657 campi) | 81,0% (532/657) | 80,5% (529/657) | **81,3% (534/657)** |

