# 0054 — Valutare i codici come identificativi e solo i valori misurabili dell'archivio

- **Stato:** Accettato
- **Data della decisione:** 2026-12-11
- **Interessa:** `src/extraction/normalization.py` (`classify_field()`), `src/extraction/evaluation.py` (`load_dataset_truth()`, `eval_outputs()`, `build_debug_report()`), `bper-emulator/live_test.py` (`compare_record()`, che usa `classify_field()`)
- **Test:** `tests/test_normalization.py`, `tests/test_evaluation_outcomes.py`
- **Correlati:** [0017](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md) · [0027](0027-ogni-pratica-ha-un-ruolo.md) · [0032](0032-data-in-una-sola-radice.md)

## Contesto

Il valutatore della CLI e della GUI Tkinter confrontava `n_fido` come una quantità: `norm_number_str()` toglie ogni carattere che non sia una cifra o un punto e formatta il risultato con due decimali. Nell'archivio `n_fido` vale `F1`, quindi `G1` e `1` diventavano `1.00` come il valore atteso e risultavano `OK`. `rapporto` passava dal confronto testuale: i suoi valori, come `034 0744 0017 05502254`, superano 20 caratteri e il confronto approssimato (`SequenceMatcher` ≥ 0,85) accettava un rapporto con una cifra diversa. Il valutatore di training (`src/training/evaluation.py`, `normalize_value()`) tratta invece entrambi come codici. I due valutatori davano quindi esiti diversi sulla stessa lettura.

`data/dataset/valori.csv` registra per ogni valore un `Esito`. Il training misura solo `TRASCRITTO`, `VUOTO` e `NON VISIBILE` (`SCORED_OUTCOMES` in `src/training/dataset.py`). `PARZIALE` conserva un testo incompleto, `DERIVATO` un valore ricavato da altre pagine e `NON LEGGIBILE` l'assenza di una lettura affidabile. Il caricatore della CLI ignorava la colonna e valutava anche queste righe: una lettura completa di un valore `PARZIALE` risultava `WRONG`, qualunque lettura di un valore `NON LEGGIBILE` risultava `HALLUCINATED`, e un NDG `DERIVATO` poteva attivare `dataset_mismatch_guard()` ed escludere la schermata dalla metrica FILTERED.

## Decisione

- `n_fido` e `rapporto` sono identificativi. `classify_field()` li confronta con `normalize_value()` del valutatore di training: normalizzazione NFKC, maiuscole e minuscole equivalenti, spazi ignorati. Non c'è confronto numerico né approssimato. `importo_euro` resta l'unico campo confrontato come quantità, per chiave esatta e non per sottostringa. Il confronto degli NDG con `normalize_ndg()` non cambia.
- `load_dataset_truth()` tiene come verità solo le righe con un esito in `SCORED_OUTCOMES`, importato da `src/training/dataset.py` per non duplicarne l'elenco. Le altre righe finiscono in `GroundTruth.unscored` con il loro esito.
- Le righe non misurabili restano fuori da RAW, FILTERED, dettaglio per campo e report di debug. Anche `dataset_mismatch_guard()` vede solo i valori misurabili della testata. `eval_outputs()` stampa e restituisce il loro numero come `not_measurable`.
- `dati.csv` e il workbook dell'archivio precedente non hanno esiti: i loro caricatori restano invariati e tutte le righe vengono valutate.

## Alternative valutate

- **Mantenere `n_fido` come quantità e aggiungere la lettera al confronto.** Un codice non ha separatori decimali né zeri da ignorare: la normalizzazione delle quantità resterebbe un rischio per ogni nuovo formato.
- **Copiare in `src/extraction/` l'elenco degli esiti misurabili.** Due elenchi possono divergere. `training.dataset` usa solo la libreria standard e Pillow, che il motore già richiede.
- **Valutare le righe `PARZIALE` per sottostringa e le `DERIVATO` come valori normali.** Il training non le misura. Un valore parziale non dice quale lettura completa sia corretta, e un valore derivato non è sulla schermata.

## Conseguenze e verifica

Le accuratezze della CLI sulle pratiche dell'archivio diverse da quella di riferimento cambiano: le righe non misurabili escono dal denominatore, e una lettera o una cifra sbagliata in `n_fido` o `rapporto` diventa `WRONG`. La pratica di riferimento `51350695` contiene solo righe `TRASCRITTO` e `VUOTO`, quindi il suo denominatore non cambia. Anche `compare_record()` del test live sull'emulatore usa il nuovo confronto dei codici.

`tests/test_normalization.py` verifica che `F1` e `G1`, `F1` e `1`, o due rapporti diversi per una cifra siano `WRONG`, e che spazi e maiuscole non contino. Il test precedente che applicava a `n_fido` il contratto delle quantità è stato limitato a `importo_euro`. `tests/test_evaluation_outcomes.py` verifica che le righe `NON LEGGIBILE`, `DERIVATO` e `PARZIALE` non entrino nel punteggio e siano contate come non misurabili, che `NON VISIBILE` resti misurata, che un NDG derivato non attivi la guardia di mismatch e che un `dati.csv` sia valutato per intero.
