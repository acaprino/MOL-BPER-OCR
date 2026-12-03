# 0045 — Applicare il tema Qt prima del preflight

- **Stato:** Accettato
- **Data della decisione:** 2026-11-22

## Decisione

Anche il primo dialogo di avvio deve usare la palette dell'applicazione. `theme.py` resta al livello principale dell'edge-agent: applicare il tema prima del preflight deve essere possibile senza importare `ui.main_window` e, per suo tramite, il motore di estrazione.

La scelta originaria del 22 novembre 2026 sostituisce `qt-material` con palette chiara e scura, icone e foglio di stile condivisi dalle viste Qt. Conserva widget e collegamenti dei segnali. Una riscrittura QML avrebbe richiesto di rifare entrambi. L'effetto acrylic avrebbe introdotto trasparenze nella finestra di un'applicazione che cattura il monitor.

## Verifica

[Implementazione](../../src/edge-agent/theme.py) · [Contrasto delle palette](../../tests/test_theme.py) · [Rendering delle schede](../../tests/test_ui_screenshots.py)
