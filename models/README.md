# Modelli riaddestrati

Qui sono documentati i modelli locali e i checkpoint riaddestrati. Solo la promozione di un candidato
comporta la sostituzione degli asset del client. Lo storico delle corse di estrazione è in
`outputs/ocria-nano-bench/PROVENIENZA.md`, in `outputs/synth-retrain-20261201/` (cartelle non versionate) e
sui volumi Modal.

Il [contratto per forma](../docs/adr/0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) riguarda sia riconoscimento sia campi. I [confronti storici](#confronti-storici-dei-router) distinguono viewport, monitor e percorso del client. Un asset versionato non identifica lo ZIP in uso presso MOL.

## Beta PEF del 18 dicembre 2026

Il [classificatore LiLT P2](pef-beta/lilt-layout-v2/README.md) aggiorna cinque ruoli su 37 con l’encoder congelato. La validazione sulle pagine native passa da 932 a 944 valori corretti su 949. Con i filtri del client su Gestione Fidi rimane a 356 su 361. Il candidato è separato dai pesi attivi. Restano aperti il test su pratiche indipendenti e il collaudo Windows.

## Beta PEF del 17 dicembre 2026

Il [confronto dei candidati PEF](pef-beta/README.md) riguarda la testa DINOv3 dopo 320 immagini aggiuntive e l’adattamento di LiLT su 26 pratiche sintetiche. Include i risultati per forma di finestra, gli errori sui valori e le istruzioni per ricostruire il candidato LiLT. I modelli del client rimangono invariati.

## Teste DINOv3 del 17 dicembre 2026

I file in [desktop-multiapp](desktop-multiapp/) sono candidati sperimentali e rimangono fuori dal pacchetto del client. La testa attiva è ancora [screen-head.json](../src/edge-agent/assets/templates/bper/screen-head.json), impronta `7f0730d5…`. Il [confronto](../docs/riconoscimento-schermo-intero.md#prova-desktop-multiapp-del-17-dicembre-2026) motiva la decisione. Le [misure](desktop-multiapp/metrics.json) includono le impronte complete, i risultati per forma di finestra, le soglie e la prova sul monitor Linux.

| File | Uso |
|---|---|
| [screen-head-lineare.json](desktop-multiapp/screen-head-lineare.json) | Classificazione globale. Scelta dalla regola di validazione, senza coordinate per lo scatto. |
| [screen-head-patch.json](desktop-multiapp/screen-head-patch.json) | Classificazione e riquadro. Compatibile con `live_linux.py --head`, peggiora sul test di robustezza. |

## `dinov3/` — riconoscimento delle schermate PEF

**Scatto automatico.** Nel codice dal 16 dicembre 2026 la testa sulle patch di DINOv3 ViT-S/16 (`src/edge-agent/assets/templates/bper/screen-head.json`, SHA-256 `7f0730d5…`, scritta da `tools/train_screen_head.py`) individua processo, pagina e zona. Senza testa valida rimane il manuale. [Decisione e limiti](../docs/adr/0071-la-testa-decide-lo-scatto.md) · [Guida e prove](../docs/riconoscimento-schermo-intero.md)

**Compatibilità.** `src/edge-agent/assets/templates/bper/dinov3-router.json`, scritto da `tools/modal_train_shape_router.py::promote`, contiene la testa lineare a 448 px addestrata su `emulator-shapes-train-v1` e riferimenti spaziali dal [corpus HD](../docs/adr/0044-corpus-emulatore-hd.md). La testa a 224 px addestrata solo in HD, precedente al 5 dicembre 2026, perdeva affidabilità fuori da 1912 × 1012.

Il localizzatore inquadra gli scatti manuali che la testa dello schermo non nomina (la pagina la sceglie l’operatore); la testa lineare a 448 px e il localizzatore nominano e inquadrano la pagina solo nei router che non dichiarano quella testa. La vista di Gestione Fidi (da 5 a 8) la legge il testo del tooltip, quella dell’Elenco (da 1 a 3) l’intestazione della tabella e il tooltip Evidenze ([ADR 0050](../docs/adr/0050-vista-gestione-fidi-letta-dal-testo.md)). Le viste 7 e 8 dei corpus catturati prima del 4 dicembre 2026 seguono la riga della garanzia e non il testo, quindi la testa non le distingue in modo affidabile e il desktop non glielo chiede. [Dettagli](../src/training/README.md#etichette-7-e-8-dei-corpus-catturati-prima-del-4-dicembre-2026)

**Misura del router precedente.** Il 5 dicembre la combinazione del classificatore a 448 px con la regola Fidi raggiungeva 724/733 nei viewport del lotto di test. Lo [scatto automatico attuale](../docs/adr/0071-la-testa-decide-lo-scatto.md) usa un altro classificatore. Il nuovo [contratto dei desktop](../docs/adr/0077-desktop-multiapp.md) disciplina i candidati successivi.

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


## Confronti storici dei router

Le misure seguenti appartengono alle versioni indicate. Cambiano l’unità osservata, il vocabolario e talvolta le regole del testo. Per la decisione automatica attuale vedere [la lettura dello schermo](../docs/riconoscimento-schermo-intero.md).

### Errore di riconoscimento delle Note

In una prova di agosto–novembre 2026 tre barre scure allineate comparivano su 64/64 Soggetti e Fidi di addestramento e 7/7 di controllo. Mancavano nelle cinque Schede Privati. Il veto sulle barre riduceva le false Note da 39/69 a zero, mantenendo 16/17 positive. Nel controllo le false Note passavano da 7/7 a zero e restavano 2/2 positive.

Oggi `_shows_pef_table_sections` protegge la classificazione DINOv3 del ritaglio e l’allineamento parziale. Le misure precedenti riguardano il riconoscitore ritirato e non stimano la precisione della [testa di schermo](../docs/adr/0071-la-testa-decide-lo-scatto.md). Il dettaglio delle prove di geometria, centratura, scarto e confezionamento è in `a0551f0:models/README.md`.

### Viewport nativo e HD del 3 dicembre

La prima versione, `emulator-hd-v1`, contiene 2.050 screenshot di 150 pratiche sintetiche. Il router è stato misurato su 134 viste del processo, incluse 44 con tooltip, e 15 schermate **Note a Istruttoria** fuori processo.

| Router | Viste corrette | Tooltip corretti | Fuori processo accettate |
|---|---:|---:|---:|
| DINOv3 prototipi, 224 px | 114/134 | 37/44 | 0/15 |
| DINOv3 testa lineare, 224 px | 131/134 | 43/44 | 0/15 |
| DINOv3 prototipi, 448 px | 121/134 | 35/44 | 0/15 |
| DINOv3 testa lineare, 448 px | 131/134 | 41/44 | 0/15 |

Il confronto misura il routing a partire dal viewport dell'emulatore. La misura del rifiuto copre il distrattore Note a Istruttoria. [Esecuzione Modal](https://modal.com/apps/alfio-caprino/main/ap-8nhArdqRycnoaRJ6A401MZ)

### Geometria del router HD del 4 dicembre

Con `EdgeAgent_2026-12-04_OFFLINE`, passando da 1912 × 1012 a 1920 × 1065, Elenco cambiava variante, Soggetti perdeva punteggio e Fidi veniva rifiutata. Soggetti risultava rifiutata anche a 1700 × 1050. Ritagliare alle proporzioni del training recuperava Fidi su una sola pratica delle due provate.

Il set `emulator-shapes-v1` del 4 dicembre 2026 contiene 3.740 screenshot delle 30 pratiche di controllo e di test in 11 forme, con la Home in ogni forma. La colonna di controllo riproduce il risultato pubblicato: 131 viste corrette su 134 nel test, con la stessa matrice di confusione. Sul gruppo di controllo la stessa colonna dà 130 su 137, il 94,9 %: anche alla sua dimensione di addestramento la testa distribuita resta sotto il 97 %. Il router distribuito, sul gruppo di test:

| Forma | PNG | Viste corrette | Viste rifiutate | Pagine esterne accettate |
|---|---|---:|---:|---:|
| Controllo | 1912 × 1012 | 131/134 | 1 | 0 |
| Massimizzata su 1366 × 768 | 1366 × 633 | 40/134 | 15 | 0 |
| Massimizzata su 1600 × 900 | 1600 × 765 | 57/134 | 16 | 0 |
| Massimizzata su 1920 × 1080 | 1920 × 945 | 81/134 | 17 | 0 |
| Massimizzata su 1920 × 1200 | 1920 × 1065 | 59/134 | 54 | 0 |
| Massimizzata su 2560 × 1440 | 2560 × 1305 | 44/104 | 42 | 0 |
| Finestra 1700 × 1050 | 1684 × 955 | 56/134 | 15 | 0 |
| Finestra 1280 × 720 | 1280 × 720 | 35/134 | 30 | 0 |
| Zoom 90 % su 1920 × 1080 | 1920 × 945 | 65/124 | 47 | 0 |
| Zoom 110 % su 1920 × 1080 | 1920 × 945 | 61/134 | 30 | 0 |
| Scala di Windows 125 % su 1920 × 1080 | 1920 × 911 | 38/134 | 18 | 0 |

Le viste né corrette né rifiutate hanno ricevuto il nome di un'altra vista. Le pagine esterne sono le 15 Note a Istruttoria di ogni forma e la Home, rifiutata in tutte le 11 forme.

Tre forme producono PNG da 1920 × 945 e danno 81, 65 e 61 viste corrette: l'errore dipende dall'impaginazione del browser, non dalla dimensione in pixel. A 2560 × 1440 la tabella dell'Elenco entra intera, quindi Risultato ricerca e Colonne estese sono la stessa immagine in 30 pratiche su 30. Lo stesso accade con lo zoom al 90 % in 10 pratiche. Il conteggio esclude queste immagini doppie.

Il set `emulator-shapes-v2` aggiunge 90 dimensioni casuali, 3 per pratica, e Chrome massimizzato su 3840 × 2160 (PNG 3840 × 2025) e su 1280 × 1024 (PNG 1280 × 889). Contiene 5.527 screenshot con i valori attesi dei campi. Le forme della v1 danno gli stessi risultati. Sul gruppo di test il router distribuito riconosce 30 viste su 119 a 3840 × 2160 e 35 su 134 a 1280 × 1024. Sulle dimensioni casuali riconosce il 34 % delle viste: il 62 % tra 1400 e 1999 px di larghezza, il 25 % oltre i 2800 px.

Nelle finestre più larghe il router accetta la Home come vista del flusso: a 3840 × 2160 e in 10 delle 90 dimensioni casuali, larghe da 2766 a 3619 px. È l'unica pagina esterna accettata.

La lettura dei campi distribuita (PP-OCRv6, OCRia-nano e LiLT), misurata sugli stessi screenshot del gruppo di test, regge meglio del router. A 1912 × 1012 sono corretti il 94,5 % dei campi interi. Nelle forme larghe fino a 1920 px la quota va dal 92 % al 95 %, a 2560 × 1440 è del 90,4 % e a 3840 × 2160 scende al 63,7 %, con 9 valori inventati. Sulle dimensioni casuali è intorno al 93 % fino a 2800 px di larghezza e dell'82,5 % oltre.

La Scheda Privati ha ancora una sola dimensione, 1920 × 945.
Il primo riaddestramento della testa del router, il 4 dicembre 2026, usa `emulator-shapes-train-v1`: 26.232 schermate delle pratiche di addestramento in tutte le forme nominate e in 3 dimensioni casuali per pratica, anche scorse fino in fondo, più 377 Home. Con il backbone fermo sono stati confrontati sul gruppo di controllo tre ingressi: il fotogramma schiacciato a 224 px, lo stesso con bande che conservano le proporzioni, e il fotogramma schiacciato a 448 px. Il migliore, a 448 px, riconosce ogni forma nominata tra il 97,7 % e il 100 %, non accetta pagine esterne e rifiuta sempre la Home. Nelle fasce casuali si ferma tra l'84 % e l'88 % e scambia soprattutto le quattro viste di Gestione Fidi. Sulle sue schermate di addestramento le stesse fasce vanno dal 96,8 % al 99,7 %. Sul controllo la fascia peggiore sale con le dimensioni casuali per pratica, 76,5 %, 80,7 % e 84,0 % con 1, 2 e 3, ma con guadagni che calano; la fascia tra 1400 e 1999 px resta all'87 % e quella sotto i 1400 px scende con la terza dimensione. Non supera il criterio, quindi la testa distribuita resta quella addestrata a 1912 × 1012. Il candidato è stato misurato una volta sul gruppo di test.

Il set è disegnato da Chrome su Linux nei container Modal. Misura l'effetto della forma della finestra, non la resa dei caratteri di Windows.

### Router a 448 px con viste Fidi dal testo, 5 dicembre

Le prove riguardano il percorso prima della testa sul monitor e prima della distinzione testuale delle viste Elenco. Per le misure sui monitor composti era attivo il localizzatore. I risultati si riferiscono agli asset promossi nel sorgente, indipendentemente dallo ZIP installato.

Misure sul gruppo di controllo. La pagina viene dalla testa a 448 px addestrata su `emulator-shapes-train-v1`, la vista di Gestione Fidi dalla regola, la variante dell'Elenco dalla testa. Il riconoscimento della pagina non dipende dalle etichette 7 e 8.

- Ogni forma nominata e ogni fascia casuale arriva almeno al 97 %. La cella più bassa è quella delle proporzioni oltre 1,9, con 137 viste su 141 (97,2 %). Con lo zoom al 90 % le viste corrette sono 129 su 131.
- Il solo riconoscimento della pagina è corretto in 2.124 casi su 2.127, con la cella più bassa al 97,9 %.
- Il risultato è lo stesso con il margine locale a 0,10 e a 0.
- La regola è stata congelata prima di leggere il controllo, nella copia `view_rules.content.frozen.py` di `tools/view_rules.py` (SHA-256 `e8dd35e3…4b8a`). Nomina correttamente 816 viste di Gestione Fidi su 816, valutate con le etichette ricavate dal contenuto.
- Dopo la revisione la regola è passata nell'app (`src/edge-agent/text_views.py`, SHA-256 `bd2e3810…`). È stata verificata il 5 dicembre 2026 sulle righe del lettore del desktop, preparate da `preprocess_for_ocr()`: nomina correttamente 1.173 viste di Gestione Fidi su 1.173, le 816 del controllo di `emulator-shapes-v2` e le 357 di `emulator-shapes-control-random-v1`, con ogni cella al 100 %. Il riconoscimento del tooltip non trova alcuna riga nelle 345 viste senza tooltip e ne trova esattamente una in ognuna delle 828 viste con tooltip. Due errori di lettura non cambiano la vista: 340175 invece di 340176 a 3840 × 2160, e «5OSTEGNI», risolto dal codice 457. Esecuzione: `/recvol/fidi-text-check-v1/20261205T065319`, strumento `tools/fidi_text_check.py`.
- Sul nuovo lotto di controllo con 90 dimensioni casuali (`emulator-shapes-control-random-v1`), la testa scelta riconosce 753 viste su 764, non accetta per errore alcuna pagina e rifiuta 90 Home su 90. Le celle più basse sono le larghezze sotto i 1400 px e quelle tra 1400 e 1999, con 159 viste su 163 ciascuna (97,5 %).
- La testa è stata scelta con una regola fissata prima di ogni misura (SHA-256 `e30635f3…caad`). Una testa riaddestrata con le etichette corrette dà lo stesso risultato sul lotto e sbaglia una vista in più sul pannello di scelta.

Misura unica sul lotto di test (`emulator-shapes-test-random-v1`, 5 dicembre 2026). Il candidato congelato è la testa a 448 px (SHA-256 `79663d6c…`) con la regola `text_views.py` (`bd2e3810…`) e la soglia dell'app, max(soglia della testa, 0,10). Gli hash della testa, della regola, dei sorgenti e delle quattro tabelle sono stati registrati prima della lettura. La stessa procedura, ripetuta prima sul lotto di controllo, ha riprodotto cella per cella le 753 viste su 764. Il gruppo di test di `emulator-shapes-v2` era già stato letto e non conta (ADR 0027).

- Ogni cella supera il 97 %: 724 viste corrette su 733. La cella più bassa è quella delle proporzioni oltre 1,9, con 237 su 241 (98,34 %). Le larghezze vanno dal 98,56 % al 99,28 %.
- Nessuna pagina accettata per errore. Sono state rifiutate tutte le 90 Home, e nessuno dei 90 fotogrammi di Note fuori catalogo è stato accettato. Una sola Note da Richiesta è stata rifiutata (9 → scarto).
- La colonna 1912 × 1012 è corretta in 131 casi su 131.
- Il solo riconoscimento della pagina è corretto in 728 casi su 733, con la cella più bassa al 98,56 %. La testa da sola, sulla vista esatta, arriva a 612 su 733 e resta sotto il 97 % in ogni cella: le viste di Gestione Fidi vanno lette dal testo.
- Errori: 1 → 3 (2), 8 → 5 (2), 2 → 1, 1 → 2, 3 → 1, 4 → 5, 9 → scarto. I due 8 → 5 sono letture «S5-IPOTECA» del codice 55 (errori OCR della prova).
- Le viste 7 del lotto sono poche: 12 alle dimensioni casuali e 2 nella colonna.

Risultato: `outputs/shape-router-v2/lot-measure-emulator-shapes-test-random-v1.json`; sul volume, `/recvol/shape-router-v2/lot-measure-v2/`.

Promozione nel sorgente, 5 dicembre 2026. `tools/modal_train_shape_router.py::promote` ha scritto la testa misurata nell'artefatto del desktop (`dinov3-router.json`, SHA-256 `2ec6209f…`). Ha prima verificato che l'hash fosse quello registrato prima della misura (`79663d6c…`). Il lato d'ingresso è 448 e la soglia della testa è 0, quindi il router accetta al margine dell'app, 0,10. Backbone, riferimenti spaziali e rilevatore restano quelli del corpus HD. La testa a 224 px distribuita prima è in `outputs/shape-router-v2/rollback/`.

Verifiche dopo la promozione, tutte su dati di controllo:

- La suite completa su Modal ha mostrato due difetti che la misura sul lotto non poteva vedere. Un monitor scuro e uniforme veniva riconosciuto come Elenco Soggetti. In un desktop remoto il localizzatore leggeva l'intero desktop invece di cercarvi la finestra. Li correggono i punti 8 e 9.
- **Finestre strette.** Il gruppo di test di `emulator-shapes-v2` ha solo 17 viste sotto i 1400 px, e un solo errore lo porta al 94 %. Per questo è stato catturato un lotto di controllo di sole finestre strette, `emulator-shapes-control-small-v1`, con 45 dimensioni da 1029 a 1397 px. Il router riconosce la pagina in 400 viste su 408 del lotto e in 16 su 17 del gruppo di test: 416 su 425, il 97,9 %. Non accetta pagine per errore e rifiuta 45 Home su 45. Il test della fascia unisce i due insiemi, con la soglia del 97 % invariata.
- **Schermate vuote.** Il filtro sulle schermate uniformi non scarta alcuna delle 4.880 schermate di controllo. La più uniforme è una Home in una finestra di 3654 px, con deviazione 5,5; una pagina del flusso non scende sotto 6,3 (`outputs/shape-router-v2/app-probes/blank-stddev.json`, `blank-guard.json`).
- **Finestre del sistema, monitor composti.** Su 90 finestre di browser con la barra, il router riconosce 68 pagine su 71 come prima e non accetta alcuna delle 19 pagine fuori catalogo. Su 132 desktop remoti con una finestra annidata, il localizzatore trova la finestra con IoU almeno 0,9 in tutti i 132 casi. Il router riconosce 105 pagine su 108 e accetta una sola delle 24 pagine fuori catalogo: una Note che la testa accetta anche da sola. Prima della correzione il localizzatore dava la pagina giusta in 69 casi su 108. Leggendo l'intero desktop, la testa accettava 9 delle 24 pagine fuori catalogo (`locate-fixed.json`, `nested-window.json`).
- **Percorso del desktop.** Sui 481 monitor composti della misura precedente, il router riconosce 339 pagine su 385, come la testa congelata, e accetta per errore 10 pagine invece di 11 (`desktop-path-shipped.json`).
- **Tempi, 2 core.** Il primo fotogramma di una finestra del browser costa circa 2,2 s di mediana per la ricerca della pagina; prima la lettura diretta costava 0,74 s. I fotogrammi successivi della stessa finestra costano 0,35 s. Un cambio dei pixel della barra (titolo della scheda, indirizzo, indicatore di caricamento) fa cercare di nuovo la pagina. Una pagina annidata in un desktop remoto costa circa 3,1 s a ogni fotogramma che cambia.

Gli strumenti sono `::blank`, `::nested`, `::blank_guard_run`, `::locate_rerun`, `::desktop_shipped` e `::small_route` di `tools/modal_train_shape_router.py`. I risultati sono in `outputs/shape-router-v2/app-probes/`.

Con tutte le correzioni la suite completa su Modal passa: 2.114 test, 22 saltati, nessuno fallito.
