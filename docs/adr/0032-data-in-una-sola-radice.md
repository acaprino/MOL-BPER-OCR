# 0032 — Conservare schermate e verità della CLI in `data/dataset`

- **Stato:** Accettato
- **Data della decisione:** 2026-11-22

## Contesto

`data/` portava la storia di come le pratiche erano arrivate: `pratiche/` e `revisione/` con lotti
dai nomi diversi (`riscontro-2026-10-07`, `lotto-…`, `riferimento-…`), le verità `ground-truth-v3.1`
… `v3.5`, le letture OCR e i run dei modelli, uno spike archiviato. Le schermate avevano due schemi
di nome (`Elenco_dx`, `Elenco_tooltip1` e `Elenco2`, `GestioneFidi3`) e i dati di una stessa consegna
stavano in tre cartelle. Il responsabile del progetto ha chiesto il 2026-11-22 di dimenticare il
passato e di ripartire da zero: un archivio pulito di pratiche, come se il modello si addestrasse
ex novo, senza lasciare accanto quello vecchio.

## Decisione

- L'archivio strutturato risiede in `data/dataset/`. Le fonti documentali ricevute sono conservate a parte in `data/fonti/`. L'archivio comprende
  - `pratiche/<id>/<pagina>-<NN>.png`: le 240 schermate in perimetro delle 33 pratiche, con nomi uniformi
    (`elenco`, `soggetti`, `gestione-fidi`, `note`, `scheda-privati`; base per prima, due cifre).
    Le 22 schermate off-topic non entrano.
  - `schermate.csv`, `valori.csv`, `pratiche.csv`: schermata (pagina, numero, variante, impronta,
    dimensioni), verità (2.051 valori con campo, chiave canonica ed esito) e ruolo di ogni pratica.
- I risultati CLI e i ritagli di debug vanno in `OUTPUT_DIR`, per default `outputs/<nome cartella input>`. Il corpus dedicato ai modelli segue l'ADR 0044.
- Il ruolo di ogni pratica (addestramento 18, controllo 2, test 13, ADR 0027) è conservato; lotto e
  gruppo no.
- `tools/build_dataset_archive.py` ha prodotto l'archivio dalla v3.5 e dal vecchio archivio delle
  pratiche, verificando l'impronta di ogni immagine prima di scrivere. Rifiuta una destinazione
  non vuota.
- `resolve_ground_truth()` legge i valori di una cartella da `dati.csv` se c'è, altrimenti da
  `valori.csv` due livelli sopra (`load_dataset_truth()`, chiavi come `elenco-01`); resta, per ultimo,
  il `pratiche.xlsx` accanto alla cartella. L'input predefinito della CLI è
  `data/dataset/pratiche/51350695`.
- `dati.csv` e `fotogrammi.json` della pratica di riferimento (`screen 1..9`), che il simulatore e i
  test del catalogo di pagine leggono, stanno in `tools/reference/`.

## Provenienza dei bundle storici

Le tre tabelle collegano ogni schermata alla pratica e ai valori revisionati. Consentono di ricostruire la provenienza delle misure archiviate. Per i dataset dei nuovi modelli vale l’ADR 0044.

## Conseguenze e verifica

- Il vecchio albero resta nella storia git: `git checkout b2d4b80 -- data` lo ripristina. I due
  `model.safetensors` (1,1 GB ciascuno), che git non ha mai avuto, sono stati spostati in
  una cartella fuori dal repository.
- L'archivio ha le stesse 33 pratiche, 240 schermate e 2.051 valori della v3.5, ogni immagine con la
  stessa impronta e ogni valore su una schermata esistente.
- Per `51350695` la CLI carica dalle nuove tabelle le stesse 77 terne (schermata, campo, valore) del
  vecchio foglio, a parte la chiave della schermata (`Elenco_dx` diventa `elenco-02`); le nove
  schermate di riferimento hanno gli stessi byte.
- Suite completa (compresi i 18 test del classificatore DINOv2 che leggono le schermate di
  `51350695`) verde; test nuovi in `tests/test_dataset_archive.py`, `tests/test_practice_truth.py` e
  `tests/test_training_dataset.py`.
- Il dataset ricostruito dall'archivio con le vecchie letture OCR di 149 schermate di addestramento e
  controllo (rinominate) dà 147 esempi identici a quelli della v3.5 per valori, etichette, esito degli
  allineamenti e impronte; negli altri 2 una parola è spostata fino a 3 px. L'audit degli split passa.
- Non verificato in locale: i test di browser del simulatore (`tests/browser`); i loro percorsi sono
  stati aggiornati ma non eseguiti.
