# 0053 — Fondere le righe dei soggetti per soggetto, non per numero di riga

- **Stato:** Accettato
- **Data della decisione:** 2026-12-11
- **Interessa:** `src/edge-agent/practice_consolidation.py`
- **Test:** `tests/test_subject_tuples.py`
- **Correlati:** [0017](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md) · [0018](0018-appiattimento-soggetti-con-merge-e-provenienza.md) · [0028](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) · [0033](0033-correzioni-ed-export.md)

## Contesto

Il consolidamento del desktop fondeva ogni campo della pratica con `pick_best()`, cella per cella, compresi i dodici campi `ndg_i`, `denominazione_i` e `ruolo_i`. Il decoder numera le righe di Elenco Soggetti nell'ordine dei marcatori numerici letti sotto l'intestazione NDG. Se uno scatto perde un marcatore, le righe scorrono: la riga 1 di uno scatto può essere la riga 2 di un altro. Le confidenze sono inoltre diverse per colonna. La fusione per numero di riga poteva quindi esportare l'NDG di un soggetto con il nome e il ruolo di un altro, e lo stesso NDG su due righe.

Con uno scatto che legge `111 ROSSI Intestatario` e `222 BIANCHI Garante` e un secondo che legge `222 BIANCHI Garante` in riga 1 con un NDG più sicuro, la riga 1 esportata diventava `222 ROSSI Intestatario`. Le catture ripetute di Elenco Soggetti sono frequenti, perché una lettura incompleta chiede all'operatore di acquisire di nuovo la vista.

## Decisione

Una riga di soggetto `(ndg_i, denominazione_i, ruolo_i)` si fonde con le altre letture dello **stesso soggetto**, mai con la riga che ha lo stesso numero in un altro scatto.

- Il soggetto si riconosce fra gli scatti dall'NDG del soggetto normalizzato con `normalize_ndg()`, non dal numero della riga.
- Una riga con un NDG mai visto, ma con la stessa denominazione (senza differenze di maiuscole e spazi) di un soggetto già noto, è una lettura sbagliata dell'NDG di quel soggetto. Vale solo se nessun'altra riga dello stesso scatto è già associata a quel soggetto per NDG o per denominazione: due righe dello stesso scatto sono sempre due soggetti, anche se omonimi.
- Riconosciuto il soggetto, ogni cella (NDG compreso) si sceglie con `pick_best()` fra le sue letture: il non nullo prevale, poi la confidenza maggiore, a parità resta la cella già conservata. Letture parziali dello stesso soggetto si completano, e una lettura più sicura dell'NDG sostituisce quella sbagliata. Le celle combinate appartengono sempre allo stesso soggetto, quindi non si crea un soggetto inesistente.
- I soggetti occupano le righe 1-4 nell'ordine in cui sono stati visti la prima volta. Una lettura migliore aggiorna le celle senza spostare la riga.
- Una riga senza NDG leggibile non identifica un soggetto. Viene scartata se la pratica ha almeno un soggetto con NDG. Se nessun NDG di soggetto è stato letto, le righe senza NDG si fondono per numero di riga come tuple intere: si conserva la tupla con più celle lette e, a parità, con la cella letta più debole più sicura, perché senza identità non si può sapere se due righe con lo stesso numero sono la stessa persona.
- Gli altri 33 campi continuano a usare `pick_best()`, e stato e fase dell'elenco verificato continuano a seguire l'ordine degli scatti.
- Le correzioni dell'operatore sui campi numerati si applicano dopo la fusione e prevalgono, come stabilito dall'[ADR 0033](0033-correzioni-ed-export.md). Ogni cella conserva la forma `value`, `confidence`, `evidence_text`, `section` usata dalla tabella e da Excel.

## Alternative valutate

- **Continuare a fondere per cella e per numero di riga.** Produce soggetti inesistenti quando le righe scorrono fra gli scatti.
- **Fondere le tuple per numero di riga.** Mantiene l'integrità della tupla, ma con un marcatore perso associa la stessa riga a soggetti diversi e duplica gli NDG.
- **Conservare per ogni NDG la tupla intera migliore.** Era la prima versione di questa decisione. Perde informazione: due letture parziali dello stesso NDG, una con il nome e una con il ruolo, restano incomplete. Inoltre un NDG letto male restava per sempre un soggetto distinto: la lettura corretta successiva compariva come un'altra riga, con la stessa persona due volte, o veniva esclusa se i soggetti erano già quattro.
- **Riconoscere anche le righe senza NDG dalla denominazione.** Una denominazione letta male creerebbe un soggetto in più. Le righe senza NDG restano quindi solo nelle sessioni in cui nessun NDG di soggetto è leggibile.

## Conseguenze e verifica

Un NDG letto male si corregge solo se la stessa riga porta anche la denominazione letta uguale. Un NDG letto male insieme a una denominazione letta male crea un soggetto distinto; se i soggetti distinti superano quattro, si esportano i primi quattro visti. Non si scartano in base al formato per non perdere un soggetto reale.

Due omonimi con NDG diversi restano distinti quando compaiono nello stesso scatto, come accade nella vista Elenco Soggetti che li elenca insieme. Se uno scatto mostrasse soltanto un omonimo mai visto, verrebbe fuso con l'altro: è un caso raro che si accetta in cambio della correzione degli NDG letti male.

Resta un limite noto fuori dal desktop: la pipeline VLM della CLI e della GUI Tkinter (`src/extraction/pipeline.py`, passaggio di appiattimento dell'[ADR 0018](0018-appiattimento-soggetti-con-merge-e-provenienza.md)) confronta ancora ogni campo numerato con la tabella `soggetti` cella per cella. Questa decisione non la modifica.

`tests/test_subject_tuples.py` verifica, sul percorso live per numero PEF e su quello storico per NDG, che righe scalate fra due scatti restino attribuite al proprio soggetto; il completamento di letture parziali e la scelta per cella più sicura dello stesso soggetto; la sostituzione di un NDG letto male senza duplicare la persona, con tre e con quattro soggetti; gli omonimi nello stesso scatto; l'identità per NDG normalizzato; il trattamento delle righe senza NDG; l'ordine di prima apparizione e la precedenza delle correzioni.
