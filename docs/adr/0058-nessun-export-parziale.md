# 0058 — Chiusura delle verifiche e consegna del solo Excel completo

**Accettata il 2026-12-11 · Aggiornata il 2026-12-17**  
Assorbe 0020, la verifica 0052 senza stato esplicito e 0059 accettata. Sostituisce 0055 e le eccezioni parziali di 0056 e 0057. Implementata sia nella GUI sia in `recovery_export.py`.

## Contesto e regola unica

Un file incompleto può circolare anche se marcato. Il responsabile richiede la conclusione del processo per ogni consegna. L’interruzione lascia il lavoro nell’archivio. Le versioni storiche `parziale` e `parziale-emergenza` sono ancora leggibili.

Per [pratica PEF](0056-export-per-pratica-tra-sessioni.md) servono letture concluse, verifiche chiuse, copertura obbligatoria secondo il catalogo o indisponibilità motivate, NDG coerente fra sessioni, modifiche confermate, operatore e archivio scrivibile. Una nuova lettura aperta blocca la versione successiva. Una correzione confermata permette di riesportare una pratica completa.

## Come si chiude una verifica

La Coda conserva tutti gli esiti aperti oltre la finestra degli ultimi risultati. Prima scelta è una nuova cattura valida pertinente. Ogni decisione manuale richiede motivo, operatore e ora, sopravvive al riavvio e resta riconducibile a sessione e progressivo.

| Situazione | Effetto ammesso |
|---|---|
| Scatto non attribuibile, in conflitto, fallito o scaduto | Escludere la lettura. Resta l’esito originale. L’errore escluso sostituisce i pixel del retry. Un’esclusione non aggiunge una vista mancante. |
| Lettura incompleta attribuita | «Accetta così» conserva i campi letti e conta la vista. I vuoti si correggono a parte. Escluderla perderebbe valori validi. |
| [Discordanza numerica della nota](0064-doppia-lettura-nota.md) | Nessuna delle due azioni sulla singola lettura. Serve una nuova lettura coerente. |
| Vista indisponibile o NDG discordante | Dichiarare indisponibile la vista o escludere la sessione con motivo. La sessione esclusa resta consultabile e riammettibile. |

## Contratto del file e arresti

- Una riga dati per `pratica-<N>_v<K>.xlsx`, con [registro versioni](0057-versioni-export-acquisizioni-operatore.md). I testi, incluse formule digitate, si scrivono come stringhe. NDG e denominazione aprono le 45 colonne. Numero PEF anche nel commento dell’NDG. La preparazione usa un temporaneo nella destinazione e la pubblicazione protegge un file già esistente.
- `field_definitions.py` distingue cinque sorgenti dai quattro gruppi di `excel_export.py`. I 13 campi di `scheda_privati` mantengono `export_group_key=note_da_richiesta`. `resolve_field_export_group_key` usa altrimenti `page_key`. La correzione della provenienza non cambia colonne, etichette personalizzate o viste del router.
- Le righe storiche senza numero hanno Excel di sessione senza versionamento PEF. Nessuna uscita con letture in corso o da verificare. In emergenza `--recovery-export` richiede `--operatore`, esclude anche le righe di sessione con bozze pendenti e riporta il lavoro da riprendere in `riepilogo.txt` senza NDG.
- Solo se l’unico blocco è la scrittura dell’archivio, `complete_but_unrecordable` consente `pratica-<N>_non-registrata_<data>.xlsx`. Foglio Stato export e proprietà indicano NON REGISTRATA. Un promemoria con ID, pratica, file, data, digest e operatore, senza valori di campo, viene acquisito nel registro alla riapertura.

La completezza riguarda il processo. Una vista accettata può contenere valori vuoti e la guida in corso può aggiornarsi più tardi del riepilogo. La qualità dei valori resta da verificare.

[Uso](../navigazione-edge.md) · [Coda](../../tests/test_queue_review.py) · [Copertura](../../tests/test_workbook_export_coverage.py) · [Excel](../../tests/test_excel_export.py) · [Emergenza](../../tests/test_recovery_export.py)
