# 0050 — Identità testuale, fase e viste di Elenco e Gestione Fidi

**Fidi accettata il 2026-12-05, proposta il 2026-12-04 · Aggiornata il 2026-12-17**  
Integra 0065 e 0066, proposte del 2026-12-15 implementate. La [0071](0071-la-testa-decide-lo-scatto.md) cambia la provenienza della pagina iniziale.

## Contesto

Un tooltip occupa pochi pixel. Scorrimento, barre e pannelli cambiano i punteggi visivi più della differenza fra due viste. Una regola specifica del browser fallirebbe dentro un terminale o un desktop remoto. Usiamo l’OCR già eseguito sullo scatto per capire che cosa contiene e applicare i campi obbligatori giusti.

## Decisione

`assets/workflow.json` (revisione 2) descrive regole `recognition`. `screen_identity.py` combina `all`, `any`, `min_any` e `none` sui prefissi di riga a parola intera. Normalizza accenti, spazi, maiuscole, scambi OCR e brevi segni iniziali. Tollera un errore da otto caratteri in su. Due applicativi plausibili lasciano l’identità indeterminata. Due pagine concorrenti conservano solo l’applicativo.

PEF richiede almeno due fra Gestione Pratiche, Ricerca Pratica ed Elenco Pratiche. Elenco richiede due indizi del gruppo filtri/esportazione/legenda/attesa, Soggetti e Fidi tre indizi dei rispettivi gruppi. Per Note vale il titolo «Nota della richiesta», perché la linguetta compare anche in Fidi. La fase viene dal blocco del Navigatore contenente il passo, con somiglianza minima 0,6 per fase e 0,7 per passo. Un’intestazione ignota interrompe il blocco, un passo duplicato rende incerta la fase. Fuori catalogo vale solo l’unica fase con passi. `_screen` descrive quanto visibile senza avanzare il processo.

| Pagina | Regola in `text_views.py` |
|---|---|
| Elenco 1–3 | Riga intera «Origination BSTORE» → 3. Esclusi gli altri tooltip, anche quelli con suffisso. Altrimenti usare la prima intestazione con almeno due etichette. N° o Tipo intero → 1, entrambi nascosti o tagliati → 2. Senza intestazione resta 1. La vista 2 richiede `creazione`. |
| Fidi 5–8 | Primo tooltip dall’alto con codice, trattino e descrizione. Senza tooltip → 5. Codice fido (normalmente sei cifre, soglia del parser quattro) → 6 prima di cercare IPOTECA. Garanzia 457 o SOSTEGNI → 7, IPOTECA → 8. Altra garanzia → `other` in `fidi_view`, riportata alla base 5 da `fidi_screen`. La posizione della riga non identifica la garanzia. |

## Risoluzione dello scatto

`LocalExtractionClient._page_read` riceve `view_from_text` per gli automatici. A parità di lato (elenco o fascicolo aperto) la pagina nominata dal testo prevale, poi si applica solo la regola di vista pertinente (`_elenco_view` o `_fidi_view`). Se il testo tace rimane la pagina ammessa dalla testa, inclusa l’eventuale correzione visiva. Un passaggio fra lati conserva il nome iniziale e richiede verifica. Il manuale conserva la scelta dell’operatore. La guida usa la pagina per la stabilità, la vista risolta per copertura e requisiti. Un timeout senza vista non prova la vista base. L’impronta dei pixel e il contesto consentono di riconoscere una rilettura equivalente.

## Conseguenze e limiti

Una finestra larga può mostrare entrambe le estremità dell’Elenco e produrre sempre 1. Per 2 resta la selezione manuale. Testo illeggibile e titoli di Note fuori schermo limitano le correzioni. Aggiungere regole per AS400 o Word non estende le classi visive ammesse. Riscontri per geometria e conferma delle proposte restano aperti.

[Catalogo](../../src/edge-agent/assets/workflow.json) · [Misure](../riconoscimento-schermo-intero.md) · [Test identità](../../tests/test_screen_identity.py) · [Viste](../../tests/test_text_views.py) · [Lettore](../../tests/test_offline_extraction.py)
