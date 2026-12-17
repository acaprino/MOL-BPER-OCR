# Fotogrammi di desktop dal vivo

Fotogrammi presi dalla prova dal vivo del 16 dicembre 2026 ([misure di inquadratura](../../../docs/riconoscimento-schermo-intero.md#misure)):
Xvfb 1920 × 1080 con Xfce, Chromium sul simulatore BPER guidato da `bper-emulator/live_driver.cjs`. Mostrano solo
pratiche del simulatore, nessun dato reale.

| File | Cosa mostra | Test |
|---|---|---|
| `chromium-massimizzato-sotto-pannello.png` | Chromium massimizzato sotto il pannello di Xfce, su una pagina di dettaglio (pratica `sim-018`) | `tests/test_window_finder.py` |

## Dettagli su desktop sintetici

Le tre immagini `detail-4.png`, `detail-5.png` e `detail-9.png` vengono dal simulatore, pratica sintetica `sim-006`, nei contenitori di `tools.desktop_scenes`. Le pagine sono rispettivamente Soggetti (1312 × 738 al 150%), Fidi (1280 × 720 al 150%) e Note (1312 × 738 al 125%). In `test_bper_capture_framing.py` si riproducono i rettangoli e le classificazioni errate della testa, poi si controlla la pagina acquisita e il rifiuto in assenza di una pagina ammessa.
