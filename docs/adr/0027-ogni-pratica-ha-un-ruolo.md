# 0027 — Archivio storico, verità della CLI e indipendenza delle pratiche

**Accettata il 2026-11-07 · Aggiornata il 2026-12-17**  
Assorbe 0024 e 0032. Implementata nei lettori dell’archivio e nella valutazione da file.

## Problema e decisione

Lotti, duplicati e nomi di schermata diversi rendevano ambigua la provenienza delle metriche. `data/dataset/` collega `pratiche/<id>/<pagina>-<NN>.png` a `schermate.csv`, `valori.csv` e `pratiche.csv`. Sono 240 schermate in perimetro, 22 escluse e 2.051 valori revisionati nella migrazione dalla v3.5. Le fonti documentali restano in `data/fonti/`. `tools/build_dataset_archive.py` verifica le impronte e rifiuta una destinazione non vuota.

`resolve_ground_truth` cerca prima `dati.csv` locale, poi `valori.csv` due livelli sopra per chiave schermata, infine il foglio `pratiche.xlsx` adiacente. La CLI parte dalla pratica 51350695, già usata durante lo sviluppo. Riferimenti del simulatore e del catalogo in `tools/reference/`. Risultati e ritagli in `OUTPUT_DIR`, normalmente `outputs/<cartella input>`, fuori dall’archivio.

## Invarianti di separazione

- `read_archive` conserva 18 pratiche di addestramento, 2 di controllo e 13 di test. Ruoli mancanti o sconosciuti sono errori. `include_test` rende esplicito l’accesso. Conservare il ruolo permette di interpretare i checkpoint esistenti.
- `audit_splits` considera pratica, immagini e identità dei clienti. `INSTITUTIONAL_NDGS` esenta solo l’ente garante 11153238, dichiarato nel manifest. Trattarlo come cliente produrrebbe falsi allarmi. Le sue righe ricorrenti non sono una prova cieca. L’eccezione non elimina il Fondo dai valori da leggere.
- Il permesso del 24 novembre di leggere anche su Modal i pixel di test per OCR storico non autorizza la scelta di parametri sui valori riservati. Se la lettura ha guidato una scelta, documentare la contaminazione. Nessuna estensione del permesso alla generazione esterna di immagini.

## Conseguenze

L’archivio serve alla CLI e alla ricostruzione delle [misure storiche](0054-valutazione-vlm-identificativi-ed-esiti.md). Per nuovi candidati valgono [corpus nativi](0044-corpus-emulatore-hd.md) e, per la testa, [desktop-multiapp](0077-desktop-multiapp.md). L’accesso ai pixel non prova l’indipendenza del test.

[Registro dati](../../data/README.md) · [Lettore](../../src/training/dataset.py) · [Test ruoli](../../tests/test_training_dataset.py) · [Migrazione](../../tests/test_dataset_archive.py)
