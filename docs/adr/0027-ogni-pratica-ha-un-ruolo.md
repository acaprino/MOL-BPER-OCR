# 0027 — Conservare il ruolo e la tracciabilità delle pratiche storiche

- **Stato:** Accettato
- **Data della decisione:** 2026-11-07

## Decisione

In `data/dataset/pratiche.csv` le 33 pratiche revisionate conservano il ruolo assegnato nelle misure storiche: 18 addestramento, 2 controllo e 13 test. La pratica di riferimento 51350695 era già stata usata per sviluppare il motore. `read_archive()` rifiuta ruoli sconosciuti o mancanti. `include_test` rende esplicita la lettura delle pratiche riservate.

Il 24 novembre 2026 è stata ammessa la lettura OCR delle schermate di test, anche su Modal, prima del congelamento. Se una lettura ha guidato una scelta, il registro dell'archivio ne conserva traccia perché influisce sull'indipendenza della misura. I valori riservati restano esclusi dalla scelta dei parametri. [Registro dell'archivio](../../data/README.md)

## Ambito

Questi ruoli permettono di interpretare i checkpoint e le valutazioni esistenti. Dal 3 dicembre ogni nuovo dataset per addestramento, calibrazione, validazione o test dei modelli proviene dal corpus HD sintetico, con split per pratica ([0044](0044-corpus-emulatore-hd.md)). [Test del lettore dell'archivio](../../tests/test_training_dataset.py)
