# 0073 — Grafo mutui, sistemi distinti e valore delle evidenze

**Proposta del 2026-12-16 · Aggiornata il 2026-12-17**  
Integra 0076 proposta il 17 dicembre e sostituisce la gestione locale delle finestre descritta in 0074. Implementata nel simulatore e nel registro. Le regole bancarie restano da validare con MOL.

## Problema e confini

Una successione di finestre non prova quale comando sia stato eseguito. Una pagina di supporto può apparire fuori processo. L’incarico e il fascicolo evolvono indipendentemente. Il [grafo versionato](../../data/processo-mutui/grafo.json) mantiene nodi, varianti, operazioni condizionali, effetti e fonti. Duplicare questi elenchi nel browser farebbe divergere guida, registro e interfaccia.

| Sistema | Informazioni e limiti della ricostruzione |
|---|---|
| Q-Task | Incarico, macrostato, stato, storico, documenti, checklist, immissione e inoltro. Una destinazione selezionata richiede conferma successiva in testata. |
| BSpace e PEF 3.0 | Accesso, ricerca, due tabelle, evidenze, stato e fase. È documentato ATT → LAV a fase IST invariata. Visualizzazione e avvio lavorazione hanno effetti distinti. |
| PEF 2.0 | Soggetti, segnalazioni, fidi, garanzie e note. Il ritorno VEP → IST dell’esercizio non definisce una regola universale. V06 mostra ATT con Compilazione PEF e ABB con Attesa delibera. |
| Documentale, DeskWorkflow e PriceLab | Fonti di identità, redditi, immobili, proposta e condizioni. Consultarle non modifica gli stati. Fascicolo PEF e allegati Q-Task hanno funzioni diverse. |
| AS400 e FICS | Ricostruzione storica del terminale 24 × 80, scelta 30 e Prestipula 01. Altre funzioni illustrative. FICS, Scheda Privati, Scheda Immobili e GEP rimangono esterni al percorso principale. |

## Contratti implementati

- `workflow()` conserva 81 nodi e 233 archi per l’atlante e i manifest di cattura. `workflow(operational=True)` espande `execution` per HTTP, HTML autonomo e `tools/registro_data_entry.py`. Dei 857 archi su 104 nodi, 715 sono proposte simulate, 139 consultazioni derivate da sequenze e 3 hanno riferimenti puntuali espliciti.
- Prima della transizione si verificano condizioni e vincoli dei campi. Un cambio di finestra può conservare la bozza, senza scritture. Consultazione guidata, conferma, annullamento e ritorno sono distinti. Ogni effetto cambia solo i dati indicati. Un incarico già lavorato si consulta senza ripetere l’inoltro.
- Il [simulatore](0075-catalogo-mutui.md) distingue completamento, inoltro, sospensione, restituzione, riciclo e abbandono. Il [client](0071-la-testa-decide-lo-scatto.md) continua a riconoscere quattro famiglie e nove viste PEF. I 269 campi di processo e 22 controlli locali non ampliano le 45 colonne Excel. Nei [desktop](0077-desktop-multiapp.md) applicazione visibile, appartenenza al processo e stato visivo sono dimensioni separate.

## Limiti da validare

In V07/C19 è confermato il passaggio a Compilazione PEF. In V10/C22 PDCGPC0012A documenta un’uscita, senza prova della sospensione PEF. Conservare titolo originale e rettifica. Il registro separa intervalli candidati, riletture e lacune. Una fonte di sezione non prova il valore o l’obbligatorietà di ciascun campo. Restano 87 chiavi da verificare, oltre a permessi, lock, eccezioni, rientri, attributo VOUCHER e servizi remoti. La delibera creditizia resta fuori dal data entry. Gli [esercizi PEF indipendenti](0075-catalogo-mutui.md#adr-0078) consentono di simularla facoltativamente.

[Guida e riscontri temporali](../processo-operativo-data-entry.md) · [Dati](../../data/processo-mutui/README.md) · [Grafo](../../tests/test_data_entry.py) · [Contratto delle catture](../../tests/test_mutui_workbench.py)
