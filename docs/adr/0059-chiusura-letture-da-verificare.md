# 0059 — Una lettura da verificare si chiude in Coda con un motivo

- **Stato:** Accettato
- **Data della decisione:** 2026-12-12
- **Completa:** [0058](0058-nessun-export-parziale.md) (la conseguenza lasciata aperta: come chiudere dalla GUI una lettura fallita o incompleta)
- **Interessa:** `src/edge-agent/local_extraction_client.py` (`exclude_reading()`, `accept_reading()`), `src/edge-agent/work_queue.py` (`EXCLUDABLE_STATES`, stato `accepted`), `src/edge-agent/ui/queue_tab.py`, `src/edge-agent/capture_navigation.py` (`counts_as_view_capture()`), `src/edge-agent/practice_versions.py` (`ReadingExclusion.accepted`, esito `inclusa, accettata incompleta`)
- **Test:** `tests/test_practice_export.py`, `tests/test_queue_review.py`, `tests/test_practice_versions.py`
- **Correlati:** [0052](0052-verifica-prima-dell-export.md) · [0057](0057-versioni-export-acquisizioni-operatore.md) · [0058](0058-nessun-export-parziale.md)

## Contesto

Senza export parziale ([ADR 0058](0058-nessun-export-parziale.md)) una lettura da verificare blocca la pratica finché non si chiude. «Escludi questa lettura» valeva solo per una lettura non attribuita o in conflitto. Una lettura fallita, scaduta o incompleta si chiudeva solo con una nuova cattura riuscita della stessa vista. Se la schermata non si riesce più a leggere, o se in banca un campo obbligatorio è davvero vuoto, la pratica restava in lavorazione per sempre. Il responsabile del progetto ha scelto la chiusura con motivo in Coda.

## Decisione

**Lettura fallita o scaduta.** In Coda compare «Escludi questa lettura», con motivo obbligatorio. La lettura non ha dati: smette di bloccare la pratica. Il suo risultato d’errore si salva insieme all’esclusione, al posto dei pixel conservati per il nuovo tentativo, così un riavvio non la rilegge.

**Lettura incompleta.** In Coda compare «Accetta così», con motivo obbligatorio, per esempio che in banca il campo è vuoto. I campi letti valgono per la pratica e la vista conta come acquisita. I campi vuoti si correggono a mano in Dati estratti, come ogni correzione. Una lettura incompleta non si esclude: perderebbe i campi letti bene.

**Firma.** Esclusione e accettazione registrano motivo, ora e operatore nell’archivio cifrato. Lo Storico versioni le mostra in «Decisioni ed esclusioni» per ogni pratica che la lettura bloccava: la pratica a cui appartiene oppure, se la pratica non è nota, quelle della sua sessione. In «Acquisizioni» una lettura accettata ha esito «inclusa, accettata incompleta». Il registro tecnico non riporta il motivo.

Una lettura chiusa così non torna da verificare, neanche dopo un riavvio. Una nuova cattura riuscita della stessa vista resta l’alternativa preferibile, e la Coda la suggerisce per prima.

## Alternative valutate

- **Due chiusure per campo** («valore inserito a mano» o «campo assente in banca», per ogni campo obbligatorio mancante). Più precisa, ma aggiunge un modello di decisione per campo accanto alle correzioni, che già registrano il valore inserito a mano con operatore e data.
- **Nessuna chiusura.** Una pratica con un campo vuoto in banca non si esporterebbe mai.
- **Esclusione anche della lettura incompleta.** Toglierebbe dalla pratica anche i campi letti bene.

## Conseguenze e verifica

- Un archivio con accettazioni (`review_acceptance/…`) non si apre con una build precedente, come già un archivio con il registro dell’[ADR 0057](0057-versioni-export-acquisizioni-operatore.md).
- La Guida alla pratica nella scheda Cattura segue le letture man mano che arrivano: una vista accettata dopo risulta acquisita nello stato dell’export, non subito nella guida della cattura in corso.

`tests/test_practice_export.py` verifica che una lettura fallita o scaduta esclusa con un motivo sblocchi l’export, che dopo un riavvio resti esclusa e non venga riletta, e che l’esclusione compaia firmata nello storico. Verifica anche che una lettura incompleta non si escluda, che accettata con un motivo sblocchi l’export, conservi i campi letti e lasci correggere a mano quello vuoto, resti accettata dopo un riavvio e compaia firmata nello storico, e che senza motivo nulla cambi. `tests/test_queue_review.py` verifica che la Coda offra solo «Escludi questa lettura» per una lettura fallita e solo «Accetta così» per una incompleta, e che il motivo inserito chiuda la lettura. `tests/test_practice_versions.py` verifica l’esito «inclusa, accettata incompleta».
