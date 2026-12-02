# 0042 – Inquadratura su finestra attiva senza titolo obbligatorio «BPER» e guardie anti-falsi-positivi

**Accettata il 2 dicembre 2026.**

## Contesto

L’[ADR 0001](0001-normalizzazione-inquadratura-frame.md) collegava la normalizzazione del frame a `window_title_contains = BPER` in `src/edge-agent/config.ini` e `BPERCaptureWorker._window_rect()` scartava il rettangolo della finestra attiva ogni volta che il filtro era vuoto oppure non compariva nel titolo. Questo assumeva implicitamente una finestra `mstsc`/VDI o un tab intitolato «BPER».

In esercizio l’applicativo BPER può girare direttamente dentro Chrome locale (o in un client VDI) con un titolo di finestra che non contiene «BPER» (es. «Nuova PEF 3.0 - Google Chrome», «Banco di prova · Nuova PEF», indirizzo IP di Desktop Remoto). In quel caso `_window_rect()` restituiva `None`, la cattura ricadeva su `UNCHANGED` (monitor intero inclusa la barra delle applicazioni) e generava l’avviso falso positivo «Finestra BPER non inquadrata».

Al tempo stesso, rimuovere il vincolo sul titolo significa che al classificatore arrivano anche le altre finestre aperte dall’operatore (Outlook, Excel, altre schede Chrome, Q-Task) o il desktop vuoto quando il browser viene ridotto a icona. Sulle misure reali dell’[ADR 0008](0008-classificatore-locale-prototipi-reali-e-classi-di-scarto.md), DINOv2 con le tre classi `SCARTO-*` e soglia `0.35` lasciava passare ~20% dei negativi reali; inoltre le pagine PEF adiacenti (es. vista 7 e vista 8) hanno similarità reciproca fino a `0.991` (margine inter-pagina `0.009`), quindi un controllo ingenuo sul margine tra prima e seconda pagina scarterebbe le pagine vere.

## Decisione

1. **Inquadratura sulla finestra attiva del monitor senza titolo obbligatorio.**
   - `window_title_contains` in `src/edge-agent/config.ini` è vuoto di default e diventa un filtro facoltativo in `ui/capture_tab.py` (`Filtro titolo finestra (opzionale)`).
   - Quando il filtro è vuoto, `BPERCaptureWorker._window_rect()` usa direttamente `window.rect` rilevato da `frame_normalize.capture_window(monitor)` per qualunque finestra applicativa attiva sul monitor (Chrome, Edge, `mstsc`, Citrix), escludendo sempre il PID dell’agent e le superfici della shell Windows.
   - `frame_normalize.py` classifica le classi Win32 `Progman`, `WorkerW`, `Shell_TrayWnd` e `Shell_SecondaryTrayWnd` (`is_shell_window()` / `CaptureWindow.is_shell`). In `capture_window()` il focus su taskbar o desktop ripiega su `WindowFromPoint` al centro del monitor (così un clic sulla taskbar o su un secondo monitor non perde Chrome); se sul monitor acquisito resta solo il desktop (`is_shell == True`, es. browser ridotto a icona), `_check_capture_source()` interrompe il contesto pratica e salta il frame senza eseguire DINOv2 né emettere falsi avvisi di inquadratura.

2. **Margine di separazione DINOv2 rispetto alle sole classi `SCARTO-*`.**
   - Sui 12 prototipi distribuiti (`bper_page_prototypes.json`), le 9 pagine PEF hanno coseno centrato contro il miglior prototipo `SCARTO-*` compreso fra `-0.258` e `-0.602` (distanza > 1.25 sui riferimenti), mentre le viste PEF simili fra loro distano solo `0.009–0.041`.
   - `BPERPagePrototypeClassifier` introduce `min_reject_margin` (esposto in `Classification.reject_margin = best_score - best_reject_score`), applicato da `MLPageRouter` con default `DEFAULT_REJECT_MARGIN = 0.10` (configurabile da `config.local_margin_min`). Rifiuta i frame ambigui al confine con `SCARTO-*` senza penalizzare viste PEF vicine fra loro e senza invalidare la cache `bper_page_prototypes.json`.

3. **Guardia OCR sui marker PEF/Scheda prima di LiLT e del consolidamento (`NOT_BPER`).**
   - In `src/edge-agent/offline_extraction.py`, `is_bper_ocr_screen(lines, words)` verifica dopo il riconoscimento OCR di riga che lo schermo appartenga a una vista BPER in ambito (PEF 3.0 Elenco Pratiche, PEF 2.0 Dettaglio / Soggetti / Fidi e Garanzie / Note da Richiesta, oppure Scheda Privati) ed esclude esplicitamente pannelli fuori ambito (`Nota all'istruttoria` / `Precedente nota all'Istruttoria` / `Note al quadro fidi e garanzie` in assenza di `Nota della richiesta`, e `Nota al deliberante` di Q-Task).
   - Se la verifica fallisce, `OfflineExtractionPipeline.extract_from_image()` salta completamente LiLT e restituisce `_status = "NOT_BPER"` con campi vuoti e `_practice_number = None`.
   - I frame `NOT_BPER` vengono marcati come `ignored` (`Ignorata · schermata non BPER`) nella coda (`work_queue.py`, `local_extraction_client.py`, `ui/queue_tab.py`), ignorati senza effetti da `SelectedPracticeFlow`, `PracticeEngine` e `CaptureNavigation`, non incrementano gli errori consecutivi di estrazione, ripristinano `_requires_selection` se avevano aperto una selezione e bloccano il re-routing sulla stessa schermata immobile finché i pixel non cambiano (`_ignored_visit_sequence`).

## Verifica

- [Classi shell Windows e selezione finestra](../../tests/test_frame_normalize.py)
- [Inquadratura Chrome senza titolo «BPER», salto desktop/browser minimizzato, filtro opzionale e avviso `UNCHANGED`](../../tests/test_bper_capture_framing.py)
- [`config.ini` con `window_title_contains` vuoto di default](../../tests/test_offline_only_mode.py)
- [Margine `min_reject_margin` contro `SCARTO-*` + verifica reale DINOv2 su tutte le 9 schermate di riferimento e `base-9a-chiuso.png`](../../tests/test_page_classifier.py)
- [Filtro OCR `is_bper_ocr_screen` e stato `NOT_BPER` senza invocare LiLT](../../tests/test_offline_extraction.py)
- [Integrazione `NOT_BPER` con `LocalExtractionClient` e `BPERCaptureWorker` senza inquinamento pratica né loop di retry](../../tests/test_bper_capture_lifecycle.py)

Verificato il 2 dicembre 2026 su Modal (`tools/modal_tests.py`): **1.630 test passati, 0 falliti** sulla suite veloce completa (`-m "not slow"`, 86% copertura sui 6 moduli core toccati) e **29/29 passati** su `tests/test_page_classifier.py` (inclusi i test `@pytest.mark.slow` con DINOv2 reale). Restano da verificare dal vivo su Windows desktop il comportamento reale di `GetClassNameW` con taskbar, multi-monitor e Chrome ridotto a icona.
