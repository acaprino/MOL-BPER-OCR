# 0051 — Verifica delle catture PEF

## Contesto

Un’unica scheda PEF leggibile poteva appartenere a un fascicolo inattivo. L’anagrafica della testata bastava a segnare Elenco Soggetti come acquisito. Gestione Fidi entrava in coda con un nome provvisorio che sopravviveva alla lettura del tooltip. Nel replay due pratiche con lo stesso NDG condividevano la stessa verità di riferimento.

## Decisione

- Il numero di un dettaglio proviene dalla testata attiva. Una lettura senza numero può seguire un fascicolo già verificato se il contesto, l’impronta della testata e l’eventuale NDG concordano. Le letture senza riscontro rimangono da verificare.
- [Il catalogo del processo](../../src/edge-agent/assets/workflow.json) dichiara i campi minimi per vista, i tooltip facoltativi e i collegamenti della Mappa. Una lettura incompleta richiede verifica nell’export. Un elenco senza una riga identificata è una consultazione.
- Una cattura conserva progressivo, contesto, processo, revisione e campi richiesti prima di passare al lettore. Il recupero applica le regole registrate allo scatto. Una sessione appartiene a un processo. Le letture di stato e fase provenienti dall’elenco verificato seguono l’ordine degli scatti.
- Il lettore offline ha una sola acquisizione in lavorazione. La pubblicazione conserva l’ordine FIFO, compresi gli errori. Una lettura riuscita di Gestione Fidi può sostituire un timeout ancora privo di vista quando coincidono revisione del processo, pratica o contesto e impronta dei pixel.
- Il replay legge la prova associata al momento dello scatto. La verità di riferimento e il confronto delle righe usano il numero pratica. Le registrazioni precedenti prive del numero restano utilizzabili per misurare il riconoscimento delle viste.

## Test

Gli [scenari Gherkin](../../tests/features) verificano associazione, copertura, transizioni, retry e ordine di pubblicazione. Il [test del replay](../../tests/test_bper_live_harness.py) usa due numeri pratica con lo stesso NDG. I test di [recupero](../../tests/test_session_recovery.py) e [formato delle catture](../../tests/test_session_frames.py) coprono la compatibilità dell’archivio.
