# 0014 — Visita, stabilità e scatto manuale nel worker di cattura

**Accettata il 2026-09-11 · Aggiornata il 2026-12-17**  
Assorbe 0015. Implementata da `BPERCaptureWorker` e `stability.py`.

## Contesto e decisione

Due pratiche possono mostrare la stessa pagina con poche cifre diverse. Bloccare un nome per tutta la sessione perde la seconda pratica. Considerare sufficiente l’invio perde anche le letture fallite. Il worker distingue permanenza dei pixel, invio ed esito.

- **Visita.** Dopo l’[inquadratura](0001-normalizzazione-inquadratura-frame.md) e prima del preprocess, dimensioni, modalità colore e BLAKE2b a 128 bit identificano il frame. Ogni differenza azzera candidato e tempo, anche nel ritorno A → B → A. La mancanza temporanea del frame non prova un cambio pagina.
- **Stabilità.** Occorrono almeno due osservazioni concordi e due secondi di permanenza. A visita invariata il tracker tollera una lettura discordante o nulla. Un duplicato può confermare il candidato senza una seconda inferenza. Il pHash limita il lavoro sui frame simili. Usarlo come identità nasconderebbe cambiamenti di NDG.
- **Attesa.** L’ingest accettato associa `(job_id, _capture_sequence)` a visita e pagina. Attesa e completamento impediscono altri invii automatici sugli stessi pixel. `captured_page_types` alimenta la guida. Un risultato vecchio può aggiornare il riepilogo senza liberare la visita corrente.
- **Esito.** Rifiuto e `ERROR` pertinente riarmano dopo un nuovo intervallo stabile. `NOT_BPER` fa ignorare la visita. Gli altri esiti la concludono, incluso `ANCHOR_UNCERTAIN` che può conservare campi utili. Ritentare a ogni ciclo saturerebbe il lettore.

## Concorrenza e manuale

Il ciclo Python del `QThread` non esegue un event loop Qt. `force_capture` accoda un comando e il collegamento diretto di `result_ready` copia solo una tupla in coda. Il worker registra il progressivo prima di consumare anche un esito immediato. Solo questo thread usa e chiude `mss` nel `finally`. Lo stop impedisce nuovi invii. Un lock nella UI non garantirebbe tale proprietà.

Il manuale usa lo stesso ingest, salta scelta automatica e stabilità e impedisce l’automatico nello stesso giro. Una richiesta identica pendente si accorpa, salvo Elenco e Fidi automatici la cui vista deve ancora emergere dal testo. Dopo il successo si può rileggere. Il retry manuale conserva la scelta, confidenza zero e campi iniziali vuoti. Animazioni continue possono impedire la stabilizzazione e rendere necessario questo percorso.

[Ordine dei risultati](0046-processo-locale-di-estrazione.md) · [Ciclo e arresto](../../tests/test_bper_capture_lifecycle.py) · [Stabilità](../../tests/test_stability.py) · [Guida operatore](../navigazione-edge.md)
