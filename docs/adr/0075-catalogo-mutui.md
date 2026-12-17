# 0075 — Simulatore mutui, chiusura del data entry ed esercizi PEF

**Proposta del 2026-12-17 · Aggiornata il 2026-12-17**  
Integra le proposte 0074 e 0078 e usa il [grafo operativo](0073-grafo-mutui-e-desktop.md). Percorsi implementati per il collaudo. Criteri didattici da confermare con MOL.

## Contesto e decisione

I 48 casi delle catture ripetevano dodici famiglie. Calcolare separatamente in JavaScript nota, fido e matrice rendeva indistinguibili anomalie volute ed errori accidentali. Il percorso multiapplicativo separa la generazione dei dati dall’esecuzione degli esercizi e dal catalogo SQLite per OCR.

- `bper-emulator/mutui.py` genera i 366 esercizi con un seme per versione, seme di pubblicazione e progressivo. Importi in centesimi. `mutui_plan.py` lega fonti, destinazioni, difformità intenzionali ed esiti. `mutui_check.py` ricontrolla identità, formule, relazioni e riproducibilità byte per byte. I pesi delle famiglie e i posti per casi rari hanno finalità didattica.
- HTTP e HTML autonomo usano il medesimo JSONL verificato per versione, cardinalità e SHA-256. La guida mostra risultati attesi. La pagina mantiene una copia in memoria per chiave, incluse quattro varianti indipendenti. Alternare casi preserva le modifiche locali. Il reset del caso è distinto da una consultazione.
- Documenti, facsimili PDF, dati, note e difformità sono sintetici. Le dodici anomalie di audit, la linea mancante, il limite LTV e le deroghe consentono di provare blocchi e rientri. La somiglianza con una registrazione riguarda lo scenario. Un facsimile generico permette un confronto di impaginazione, senza provare il contenuto della fonte.

## Vincoli dell’esercitazione

Lo studio di una pagina non produce effetti. Ogni transizione effettiva, anche dalla guida, verifica lo stesso arco. Prima della chiusura confrontare dati del modulo, fido, durata, proposta e primo richiedente. Bozze, anomalie aperte, differenze o restituzioni pendenti possono bloccarla. Si richiedono copia aggiornata della nota, matrice corrente, tipo di allegato e attributo coerenti col caso.

La matrice è un file OOXML locale con celle di testo. Salvare i dati invalida la precedente. Il confronto sui byte del file scaricato riproduce il gesto di imbarco senza servizio di upload, a costo di rifiutare anche un file risalvato con metadati differenti. Un semplice CSV perderebbe questa verifica. L’inoltro aggiorna lo storico Q-Task mantenendo lo stato PEF. Nessuna chiamata alla banca.

<a id="adr-0078"></a>

## Esercizi PEF indipendenti

Il percorso mutui insegna a chiudere il data entry. Per esercitarsi su proposta, fidi e garanzie, `workflow().exercises` espone 288 pratiche da `pef-001` a `pef-288`. La ricerca usa i numeri `89000001`–`89000288`. Ogni apertura lavora su una copia nella scheda. Ripristino, ricarica o nuova selezione ripartono dai dati iniziali. Le modifiche non raggiungono le 78 pratiche SQLite, `/api/practices.json` o `workflow().cases`.

Il [catalogo curato](../../data/processo-mutui/pratiche-pef.csv) comprende 24 casi con filmato, intervallo ed esito e 24 varianti sintetiche. In V12 la sola consultazione non apre un incarico Q-Task. Per i casi da `pef-049` a `pef-288`, [pef_scenarios.py](../../bper-emulator/pef_scenarios.py) genera quattro esercizi per ciascuna di 60 famiglie. Il numero della pratica determina il seme. Si aggiungono famiglie in coda per conservare gli ID. Il [registro di collaudo](../../data/processo-mutui/collaudo-pef.jsonl) conserva dati iniziali ed esiti attesi. Al variare delle ipotesi occorre rigenerarlo e riesaminarlo insieme al codice.

### Regole della simulazione

- La richiesta precede la proposta. Le difformità intenzionali si introducono dopo aver calcolato la richiesta. Linee e garanzie usano euro interi, con troncamento delle frazioni dopo il calcolo percentuale.
- La rata costante a regime usa TAN diviso per dodici e durata al netto del preammortamento. Nel variabile si assume il 2,25% più lo spread. L’incidenza divide rata e impegni mensili residui dei richiedenti per i loro redditi netti mensili. Esclude i redditi di garanti e terzi datori e non determina l’esito.
- Per i lavori oltre 30.000 euro l’esercizio prevede il SAL. Nella surroga distingue mutuo originario, residuo da estinguere e importo richiesto. Soglie, condizioni e corrispondenza tra quota e codice del Fondo sono ipotesi didattiche da convalidare con MOL.

Il simulatore ricontrolla documenti, firme, importi, collegamenti e garanzia del Fondo sul fascicolo corrente, senza leggere la soluzione. La guida confronta a parte le trascrizioni salvate in Q-Task con i valori iniziali dei campi selezionati. Fase, modalità di apertura, stato PEF e stato dell’incarico restano distinti. I salti dalla guida servono allo studio. Si verifica la sequenza IST → PRO → PAR → DEL dai comandi della pagina. Parere, restituzione motivata, approvazione e rifiuto sono simulazioni manuali facoltative esterne alla chiusura del data entry.

Le [prove sul catalogo](../../tests/test_pef_exercises.py) coprono riproducibilità e calcoli. Le prove nel browser distinguono [azioni ed esiti](../../tests/browser/bper_operations.cjs) e [apertura delle viste](../../tests/browser/bper_exercises.cjs).

## Separazione e questioni aperte

`workflow(capture_only=True)` conserva le prime 48 chiavi del lotto preesistente. I 366 casi, le quattro varianti, i 288 esercizi PEF e i fotogrammi dei filmati restano separati dalle 96 pratiche del [piano desktop](0077-desktop-multiapp.md). Per addestrare su nuove viste occorre registrarle, separare le pratiche per partizione e acquisire un lotto nativo distinto secondo [0044](0044-corpus-emulatore-hd.md) e [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md). La scelta dell’analogo precede la misura visiva per evitare selezioni favorevoli. [Confronto e lacune](../processo-operativo-data-entry.md#confronto-con-le-registrazioni) e risposte MOL devono chiarire anomalie, criteri di chiusura ed esiti reali.

[Catalogo e rigenerazione](../../bper-emulator/README.md#catalogo-dei-366-esercizi) · [Test catalogo](../../tests/test_mutui_catalog.py) · [Azioni](../../tests/browser/bper_mutui.cjs) · [Confronto](../../tests/test_bper_confronta_mutui.py)
