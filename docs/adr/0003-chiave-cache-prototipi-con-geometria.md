# 0003 — Verificare la geometria dei prototipi all’avvio

- **Stato:** Accettato
- **Data della decisione:** 2026-08-17

## Decisione

Un vettore prodotto con una ROI diversa può avere la dimensione prevista e dare un punteggio plausibile per la pagina sbagliata. Per questo il preflight e il classificatore confrontano il campo `geometry` dell'asset con `embedding_geometry()`. La firma comprende nome del modello, ROI, lato e modalità di resize, coseno centrato, numero di classi di scarto e dimensione della griglia di patch. Il classificatore usa la ROI dell'istanza. Una firma assente o incompatibile rende inutilizzabile l'asset.

L'impronta delle immagini di origine da sola non rileva una trasformazione diversa. La firma enumera esplicitamente i parametri e richiede manutenzione: interpolazione, normalizzazione e revisione dei pesi possono cambiare gli embedding anche mantenendo il nome del modello. Il pacchetto verifica separatamente l'integrità dei pesi ([0031](0031-modello-dinov2-nel-pacchetto.md)).

## Verifica

[Calcolo e controllo della firma](../../src/edge-agent/page_classifier.py) · [Test dei prototipi incompatibili](../../tests/test_page_classifier.py)
