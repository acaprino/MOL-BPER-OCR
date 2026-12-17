# 0017 — Identificativi NDG e valutazione dei dati misurabili

**Stato** · Accettata  
**Origine** · 16/10/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0024, 0054

## Motivazione e scelta

La valutazione e il consolidamento condividono la normalizzazione. Gli identificativi seguono il dominio del campo. Il Fondo di garanzia non identifica una persona. Separare i valori valutabili da assenze e dati privi di riscontro.

## Conseguenze e limiti

Una media priva del denominatore di copertura nasconde i campi esclusi. Il numero pratica resta la chiave del fascicolo anche quando due casi condividono l’NDG.

<a id="adr-0017"></a>

## Identità NDG condivisa tra valutazione e consolidamento

- **Interessa:** `extraction/normalization.py`, `edge-agent/practice_consolidation.py`
- **Test:** `tests/test_normalization.py`, `tests/test_practice_consolidation.py`

`normalize_ndg()` vive in `extraction/normalization.py`. Il consolidamento la
importa da lì, conservandola disponibile anche attraverso l'import storico da
`practice_consolidation`. La usano sia `classify_field()` per le cinque chiavi
`ndg`, `ndg_1`, `ndg_2`, `ndg_3`, `ndg_4`, sia `dataset_mismatch_guard()`.

La funzione restituisce `None` per un valore non letto, conserva soltanto
lettere ASCII e cifre, uniforma le lettere in maiuscolo e rimuove gli zeri
iniziali solo quando l'identificatore risultante è interamente numerico.
Perciò `0012345` equivale a `12345`, mentre `0012345/A` conserva gli zeri.
Gli NDG normalizzati vengono confrontati per uguaglianza, senza fuzzy matching.

Restano le regole di nullità e i relativi stati della classificazione. La
guardia mantiene il fallback ai soggetti quando manca l'NDG di testata e il
confronto della denominazione tramite `norm_text()`. Un identificativo non
letto non costituisce da solo un mismatch. `importo_euro` e `n_fido`
mantengono il confronto con `norm_number_str()`.

### Alternative valutate

- **Correggere il normalizzatore delle quantità.** Renderebbe ambigui importi
  e identificatori e cambierebbe i confronti numerici estranei al problema.
- **Copiare la regola nel valutatore.** Risolverebbe gli esempi correnti ma
  lascerebbe due implementazioni dell'identità NDG da mantenere coerenti.
- **Applicare fuzzy matching agli identificativi lunghi.** Una sola cifra o
  un suffisso diverso può identificare un soggetto diverso, anche con
  similarità elevata.

### Conseguenze e verifica

RAW, FILTERED e consolidamento condividono ora la stessa identità NDG.
Questo corregge il confronto delle letture, senza cambiare il testo estratto
o garantire che un NDG riconosciuto corrisponda ai pixel della schermata.
Le sessioni storiche raggruppano per NDG. Nelle catture con contesto il numero pratica PEF distingue fascicoli diversi dello stesso cliente (ADR 0043).

`test_ndg_classification_accepts_equivalent_identifiers` e
`test_ndg_classification_rejects_distinct_identifiers` proteggono separatori,
zeri, suffissi e identificativi lunghi su tutte le cinque chiavi. I test
`test_dataset_guard_accepts_equivalent_ndg_identifiers`,
`test_dataset_guard_rejects_distinct_ndg_identifiers` e
`test_dataset_guard_uses_subject_ndg_when_header_ndg_is_unread` coprono la
guardia. Gli altri casi di `test_normalization.py` preservano nullità,
denominazione e confronto delle quantità; `test_practice_consolidation.py`
protegge il raggruppamento live.

<a id="adr-0024"></a>

## L'NDG del Fondo di garanzia non è un'identità

`INSTITUTIONAL_NDGS` in `src/training/dataset.py` elenca gli NDG degli enti: oggi soltanto
`11153238`. Non sono identità in nessun controllo: non contano in `audit_splits()` e non sono
registrati come sovrapposizioni. Il manifest del bundle li nomina in `institutional_ndgs`.

L'NDG di un cliente in comune fra due insiemi resta rifiutato. Un altro ente trovato in più
pratiche si aggiunge all'elenco, senza spostare né escludere pratiche.

### Conseguenze e verifica

Le righe del Fondo nell'insieme di test non sono una prova cieca, come non lo erano già: il Fondo è
anche nell'addestramento.

`test_training_dataset.py` copre il Fondo in comune fra due insiemi, che è accettato, e il cliente
in comune, che è rifiutato.

<a id="adr-0054"></a>

## Valutare i codici come identificativi e solo i valori misurabili dell'archivio

- **Interessa:** `src/extraction/normalization.py` (`classify_field()`), `src/extraction/evaluation.py` (`load_dataset_truth()`, `eval_outputs()`, `build_debug_report()`), `bper-emulator/live_test.py` (`compare_record()`, che usa `classify_field()`)
- **Test:** `tests/test_normalization.py`, `tests/test_evaluation_outcomes.py`

- `n_fido` e `rapporto` sono identificativi. `classify_field()` li confronta con `normalize_value()` del valutatore di training: normalizzazione NFKC, maiuscole e minuscole equivalenti, spazi ignorati. Non c'è confronto numerico né approssimato. `importo_euro` resta l'unico campo confrontato come quantità, per chiave esatta e non per sottostringa. Il confronto degli NDG con `normalize_ndg()` non cambia.
- `load_dataset_truth()` tiene come verità solo le righe con un esito in `SCORED_OUTCOMES`, importato da `src/training/dataset.py` per non duplicarne l'elenco. Le altre righe finiscono in `GroundTruth.unscored` con il loro esito.
- Le righe non misurabili restano fuori da RAW, FILTERED, dettaglio per campo e report di debug. Anche `dataset_mismatch_guard()` vede solo i valori misurabili della testata. `eval_outputs()` stampa e restituisce il loro numero come `not_measurable`.
- `dati.csv` e il workbook dell'archivio precedente non hanno esiti: i loro caricatori restano invariati e tutte le righe vengono valutate.

### Alternative valutate

- **Mantenere `n_fido` come quantità e aggiungere la lettera al confronto.** Un codice non ha separatori decimali né zeri da ignorare: la normalizzazione delle quantità resterebbe un rischio per ogni nuovo formato.
- **Copiare in `src/extraction/` l'elenco degli esiti misurabili.** Due elenchi possono divergere. `training.dataset` usa solo la libreria standard e Pillow, che il motore già richiede.
- **Valutare le righe `PARZIALE` per sottostringa e le `DERIVATO` come valori normali.** Il training non le misura. Un valore parziale non dice quale lettura completa sia corretta, e un valore derivato non è sulla schermata.

### Conseguenze e verifica

Le accuratezze della CLI sulle pratiche dell'archivio diverse da quella di riferimento cambiano: le righe non misurabili escono dal denominatore, e una lettera o una cifra sbagliata in `n_fido` o `rapporto` diventa `WRONG`. La pratica di riferimento `51350695` contiene solo righe `TRASCRITTO` e `VUOTO`, quindi il suo denominatore non cambia. Anche `compare_record()` del test live sull'emulatore usa il nuovo confronto dei codici.

`tests/test_normalization.py` verifica che `F1` e `G1`, `F1` e `1`, o due rapporti diversi per una cifra siano `WRONG`, e che spazi e maiuscole non contino. Il test precedente che applicava a `n_fido` il contratto delle quantità è stato limitato a `importo_euro`. `tests/test_evaluation_outcomes.py` verifica che le righe `NON LEGGIBILE`, `DERIVATO` e `PARZIALE` non entrino nel punteggio e siano contate come non misurabili, che `NON VISIBILE` resti misurata, che un NDG derivato non attivi la guardia di mismatch e che un `dati.csv` sia valutato per intero.
