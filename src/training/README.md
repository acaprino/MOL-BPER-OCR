# Dataset e modelli su screenshot HD dell'emulatore

Ogni dataset di modello nasce dal browser che esegue l'emulatore BPER a scala nativa.
Il corpus `emulator-hd-v1` contiene PNG da **1912 × 1012** per il PEF e da
**1920 × 945** per la Scheda Privati, con etichette derivate dallo stato e dal DOM
dell'emulatore. Ogni pratica sintetica appartiene a un solo gruppo. Le registrazioni
sono fonti per lo sviluppo e la verifica di fedeltà dell'emulatore.

## Preparare i dataset

Esegui i comandi dalla radice del progetto. Ogni elaborazione gira su Modal.

1. Acquisisci gli screenshot quando pubblichi una nuova versione del corpus.

   ```powershell
   .\.venv\Scripts\python.exe -m modal run --detach tools/modal_synth_retrain.py --stage capture
   ```

2. Genera i set di righe OCRia-nano e i bundle LiLT. LiLT usa la versione del lettore
   scelta con `--rec-run`. Il suo bundle di test contiene solo le pratiche di test.

   ```powershell
   .\.venv\Scripts\python.exe -m modal run --detach tools/modal_synth_retrain.py --stage ocr-lines
   .\.venv\Scripts\python.exe -m modal run --detach tools/modal_synth_retrain.py --stage ocr-dataset
   ```

Gli screenshot e i dataset stanno nel volume Modal `ocria-nano-train`, sotto
`emulator-hd-v1/`. I riepiloghi e i manifest sono in `outputs/emulator-hd-v1/`.
Il corpus pubblicato contiene 2.050 screenshot e 143.962 ritagli di righe OCR.

| Split | Pratiche | Screenshot | Ritagli di righe |
|---|---:|---:|---:|
| Addestramento | 120 | 1.633 | 114.866 |
| Controllo | 15 | 212 | 14.870 |
| Test | 15 | 205 | 14.226 |

Il riepilogo della cattura si trova in `archive-meta/capture_summary.json`, quello
dei ritagli in `ocr-lines.json` e quello dei bundle LiLT in `ocr-datasets-<rec-run>.json`.
Il bundle di test LiLT contiene le sole 205 schermate riservate. Il benchmark DINO
usa le viste PEF etichettate per il router. [Risultati e criteri](../../docs/adr/0044-corpus-emulatore-hd.md)

## Addestrare e misurare

- **Router.** Il runner DINOv3 usa il gruppo di controllo per le soglie. Il confronto
  con DINOv2 usa il gruppo di test. `--sides` indica la dimensione dell'ingresso
  del modello, applicata dopo la lettura del PNG nativo.

  ```powershell
  .\.venv\Scripts\python.exe -m modal run --detach tools/modal_train_dino_router.py --sides 224,448
  ```

- **OCRia-nano.** Avvia `--stage train-rec --rec-run emulator-hd-rec-v1` dopo la
  generazione dei set di righe. Le epoche sono valutate sul gruppo di controllo.
- **LiLT.** Avvia `--stage train-lilt` dopo la preparazione dei bundle. Usa
  `--stage eval-test --lilt-dir <checkpoint>` per misurare il candidato congelato.

Per riprodurre le metriche e la provenienza delle versioni già distribuite,
consulta [la cronologia dei modelli](../../docs/ocr-lilt.md) e
[l'inventario dei pesi](../../models/README.md).
