# Rapporto finale sul data entry dei mutui BPER

[Rapporto in PDF](report-finale-data-entry-6ba3eb9.pdf) · [Versione Word modificabile](report-finale-data-entry-6ba3eb9.docx) · [Revisione analizzata](https://github.com/acaprino/MOL-BPER-OCR/commit/6ba3eb96f0f7526de6f11e3778a11ff9e211199a)

Il rapporto del 17 dicembre 2026 descrive la revisione `6ba3eb9`. I conteggi e le prove si riferiscono a quella versione. Il percorso ordinario è riproducibile nel simulatore. Per le anomalie, MOL deve ancora confermare quando fermarsi, quando inoltrare e chi riprende la pratica.

I nove incarichi nuovi mostrano il passaggio da Checklist a Compilazione PEF in Q-Task. Il codice finale della pratica bancaria va verificato separatamente. In V10, per esempio, il messaggio PDCGPC0012A chiede di uscire dalla pratica. La sospensione PEF resta da confermare.

## Come usare il rapporto

| Pagine | Contenuto | Decisione da preparare |
|---|---|---|
| 1–3 | Sintesi, percorso ordinario, riferimenti ai dodici video | Concordare i punti di arresto e i riscontri necessari per confermare l’inoltro. |
| 4 | Esiti per canale, effetti distinti su PEF e Q-Task | Confermare i comandi, le causali, la coda destinataria e le condizioni di ripresa. |
| 5–6 | Elenco degli 87 campi incerti e dodici casi di anomalia | Identificare la fonte prevalente e il tipo di controllo da eseguire. |
| 7 | Copertura del grafo e risultati dei 178 test Python e delle 70 prove nel browser | Distinguere le prove sul simulatore dalle verifiche sugli applicativi reali. |
| 8–9 | Piano di lavoro, materiali richiesti e incontri | Assegnare le attività, concordare le scadenze e registrare le decisioni. |

## Attività interne proposte

| ID | Priorità | Azione |
|---|---|---|
| A01 | Alta | Classificare i 125 intervalli senza una vista equivalente, iniziando da V05 e V06. |
| A02 | Alta | Verificare le 48 coppie di schermate che spiegano i 95 passaggi privi di arco diretto. |
| A03 | Alta | Collegare ogni regola alla fonte, al momento osservato e alle eventuali ipotesi residue. |
| A04 | Alta | Predisporre la validazione delle 269 chiavi con particolare attenzione agli 87 requisiti incerti. |
| A05 | Alta | Preparare per ogni canale la matrice di esito, stato e fase PEF, stato Q-Task e ripresa. |
| A06 | Media | Migliorare i documenti simulati partendo dai casi in cui il facsimile generico nasconde un dato necessario. |
| A07 | Media | Integrare le varianti convalidate durante le dimostrazioni. |
| A08 | Alta | Per ogni nuova regola provare il percorso valido, il blocco e la ripresa dove applicabile. |
| A09 | Alta | Aggiornare insieme il grafo, i dati, il simulatore e la guida. |
| A10 | Alta | Preparare il collaudo con gli operatori e un verbale delle differenze residue. |

## Attività proposte con MOL

| ID | Oggetto | Risultato atteso |
|---|---|---|
| M01 | Percorso ordinario | Sequenza approvata dalla ricerca dell’incarico alla consegna. |
| M02 | Stati e transizioni | Combinazioni ammesse e riscontro finale per ciascun sistema. |
| M03 | Anomalie per canale | Criteri per sospendere, riciclare, abbandonare, restituire o inoltrare. |
| M04 | 87 campi incerti | Obbligo, condizione, valore mancante e conseguenze per salvataggio e inoltro. |
| M05 | Altre 182 chiavi | Conferma o correzione della classificazione proposta. |
| M06 | Fonti discordanti | Ordine di prevalenza e autorizzazione alla rettifica. |
| M07 | Calcoli e trasformazioni | Formule, arrotondamenti e corrispondenze tra codici. |
| M08 | Dodici anomalie | Decisione motivata per gli esercizi da mutui-049 a mutui-060. |
| M09 | Registrazioni mirate | Dimostrazioni con dati sintetici o oscurati, stato iniziale, azione e conferma finale. |
| M10 | Accettazione | Verbale condiviso con scostamenti, responsabili e date di riesame. |

## Incontri e chiusura

Si propongono due incontri da 90 minuti. Il primo riguarda esiti, stati e ripresa. Il secondo riguarda campi, fonti, trasformazioni, nota e matrice. Dopo il recepimento dei chiarimenti, un terzo incontro di collaudo permetterà agli operatori di ripetere i percorsi ordinari e alternativi.

Per ogni prova registrare il caso, il ruolo dell’operatore, lo stato iniziale in ciascun sistema, il documento consultato, il comando, il risultato atteso e quello ottenuto. Per ogni scostamento indicare la decisione, chi la approva e la data di validità. La chiusura richiede la verifica delle correzioni e l’accettazione esplicita degli eventuali limiti residui.
