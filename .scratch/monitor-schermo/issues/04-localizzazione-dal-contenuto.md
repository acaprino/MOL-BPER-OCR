# 04 — Localizzazione dal contenuto

**Stato:** implementato su DINOv2 ViT-S/14 (scelta reversibile in attesa del parere legale sulla DINOv3 License); in attesa di verifica finale sulla suite veloce e commit

**Bloccato da:** 03

## Cosa consegna

L'agent trova la finestra di PEF dal contenuto del fotogramma, ovunque sia sul monitor, e la consegna all'estrazione già inquadrata.

## Criteri di accettazione

- [x] I test del monitor con scrivania non uniforme e con desktop remoto passano e perdono il segno di fallimento atteso (`tests/test_screen_monitor.py`: 5 passed, 1 xfailed per Ticket 05).
- [x] La localizzazione avviene alla cattura, prima di deduplica, riconoscimento ed estrazione (`frame_normalize.normalize_frame` chiamato in `BPERCaptureWorker._grab_raw`).
- [x] Il rettangolo si conserva fra un fotogramma e l'altro; la ricerca completa parte solo quando il controllo leggero fallisce (`_cached_window_rect` + hash pixel + `edges_hold` < 1 ms + `verify_window`, coperto da 3 test in `tests/test_bper_capture_framing.py`).
- [x] Tempi misurati su Modal (CPU):
  - `window_finder.frame_window` su 380 fotogrammi del corpus (4 CPU): **120 ms mediani** (`316/317 = 99,7%` entro il 4% sulle 5 scene con bordo, `76/76` su `1912×1012`).
  - `test_page_classifier.py` + `test_screen_monitor.py` + unitari (79 test con DINOv2 reale, 2 CPU `modal_tests.py`, 36 scene complete di localizzazione + routing): **82,17 s totali** (~1,5–2 s per ricerca completa DINOv2 su 2 CPU, < 1 ms su cache hit).
- [x] Le immagini di riferimento restano coerenti con DINOv2 ViT-S/14 (prototipi già distribuiti con controllo `geometry`; quelli di un'altra geometria sono rifiutati, verificato in `tests/test_page_classifier.py`). La migrazione a DINOv3 ViT-S/16 resta un cambio isolato in `page_classifier.py` dopo il parere legale.
- [x] I test lenti del classificatore di pagina passano (`tests/test_page_classifier.py`: 100% verdi su Modal).
- [x] Rettangolo, punteggi e motivo di ogni decisione sono nel log (`logger.info("screen_monitor.locate ...")`), non nell'interfaccia.
