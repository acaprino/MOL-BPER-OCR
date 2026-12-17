# 0078. Verificare le pratiche simulate con dati e risultati attesi riproducibili

**Stato** Proposta del 17 dicembre 2026.

## Contesto

Le 24 ricostruzioni delle registrazioni e le 24 varianti curate della [guida operativa](../processo-mutui.md) documentano i casi singoli. Per collaudare un controllo occorrono esempi in cui la proposta sia corretta, un documento manchi, una garanzia sia errata o la lavorazione sia già avanzata. Una distribuzione casuale degli allegati può produrre errori estranei alla prova. Un esito storico d’altra parte non specifica come reagire a una rettifica fatta dall’operatore.

## Decisione

Conserviamo il catalogo curato. In `pef_scenarios.py` dichiariamo 60 famiglie, ciascuna con quattro esercizi sintetici numerati stabilmente. La serie va da `pef-049` a `pef-288`. Gli identificativi dei modelli rimandano al [catalogo curato](../../data/processo-mutui/pratiche-pef.csv). Non attribuiamo ai casi generati filmati, intervalli o esiti osservati. Le combinazioni di canale, prodotto, persone, documenti e condizioni sono ipotesi per l’esercizio.

La richiesta precede la proposta. Ogni pratica usa un generatore inizializzato dal proprio numero, con dati fittizi. Il [registro JSONL](../../data/processo-mutui/collaudo-pef.jsonl) conserva i dati iniziali e il controllo atteso. Aggiungere le famiglie in coda mantiene stabili gli identificativi. Se cambiano le ipotesi, rigenerare e riesaminare i dati insieme al codice.

- La rata indicativa a regime è calcolata a rate costanti, con tasso mensile pari al TAN diviso per dodici e durata al netto del preammortamento. Nel variabile usiamo un indice convenzionale del 2,25% più lo spread. Le opzioni future non sono esercitate.
- L’incidenza mensile somma rata e impegni residui a carico dei richiedenti e divide per i loro redditi netti mensili. Garanti e terzi datori non contribuiscono al reddito del nucleo. Il generatore limita gli squilibri accidentali e lascia alcuni casi con impegni elevati per il riesame. Il rapporto non determina l’esito.
- Per i lavori confrontiamo importi a cavallo dei 30.000 euro secondo l’esempio della [guida `2.3](../processo-mutui.md). Oltre questa soglia la prova prevede il SAL. Per la surroga distinguiamo mutuo originario, residuo da estinguere e importo richiesto.
- Le linee e le garanzie dell’esercizio sono espresse in euro interi. Per le percentuali tronchiamo l’eventuale frazione di euro. Negli esercizi con un difetto introduciamo la discordanza solo a valle del calcolo della richiesta.

Il simulatore ricontrolla i documenti obbligatori, le firme, gli importi, i collegamenti e la garanzia del Fondo a partire dal fascicolo corrente. La guida confronta separatamente le trascrizioni salvate in Q-Task con i valori iniziali dei campi selezionati. I controlli operativi non leggono la soluzione mostrata dalla guida.

Le nuove sezioni del navigatore sono sottoviste locali. La sequenza IST → PRO → PAR → DEL, la restituzione motivata, l’approvazione e il rifiuto sono esercitazioni manuali. Mancano evidenze sufficienti per ricostruire gli organi deliberanti, i controlli esterni e i vincoli autorizzativi reali. Lo stato PEF e quello dell’incarico Q-Task restano indipendenti. Le modifiche persistono nella singola scheda fino a ripristino o ricarica.

## Conseguenze e verifiche

Le esercitazioni restano esterne alle 78 pratiche della banca dati di prova e alle 366 del percorso mutui e alle 96 del piano desktop. Le nuove sottoviste non assegnano etichette al modello e non modificano schermate o partizioni di addestramento. L’inclusione futura in un dataset richiederà acquisizioni native, separazione per pratica e valutazione delle nuove viste.

- `tests/test_pef_exercises.py` verifica riproducibilità, struttura, dati economici e separazione.
- `tests/browser/bper_operations.cjs` confronta le anomalie iniziali con gli esiti attesi, prova le modifiche, il ritorno in istruttoria, le delibere, la prova Q-Task e i limiti di sola lettura.
- `tests/browser/bper_exercises.cjs` apre le schermate disponibili e le viste di inserimento applicabili a ogni esercizio.

## Ricerca e modalità di apertura


Il [catalogo dichiarativo](../../data/processo-mutui/pratiche-pef.csv) alimenta `workflow().exercises`. La ricerca della sessione interattiva comprende anche queste pratiche. Le tabelle SQLite, `/api/practices.json`, `workflow().cases` e il manifesto di addestramento restano separati. Le prime 24 righe hanno video, intervallo ed esito. Le 24 varianti aggiuntive non ricevono un riferimento video artificiale.

La pratica ricostruita contiene dati di partenza sintetici. L’esito del filmato compare nella guida come riferimento. Il simulatore distingue fase e stato PEF, modalità di apertura e stato Q-Task. La sola consultazione V12 non produce un incarico. La corrispondenza tra quota e codice del Fondo è un dato dell’esercizio, senza valore di regola generale di concessione.

## Conseguenze

Una modifica resta nella sessione della pratica. Una nuova selezione riparte dai dati iniziali. Le azioni della guida consentono salti didattici. Le verifiche di sequenza usano invece i comandi della pagina. Report, sottopannelli, dialoghi e vista autonoma sono varianti di interfaccia. Prima di usarli come esempi DINOv3 occorre registrare le nuove viste, assegnare le pratiche alle partizioni e acquisirle secondo [0044](0044-corpus-emulatore-hd.md) e [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md).

