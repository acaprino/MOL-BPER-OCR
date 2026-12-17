# 0076 — Grafo eseguibile per analisi e data entry

Proposta del 17 dicembre 2026. Integra [0073](0073-grafo-mutui-e-desktop.md) e aggiorna la gestione delle finestre descritta in [0074](0074-chiusura-data-entry.md).

## Problema

La guida conosceva meno finestre dell’interfaccia. Alcuni pulsanti passavano direttamente alla destinazione senza verificare l’arco. Il cambio di pratica cancellava le modifiche locali. Il solo stato di Q-Task non consentiva di ricostruire l’accesso a PEF. Per esempio, V06 mostra ATT con Compilazione PEF e ABB con Attesa delibera. I manifest dei desktop vincolano i nodi, le fonti e gli archi del catalogo esistente.

## Decisione

Il [grafo](../../data/processo-mutui/grafo.json) mantiene le etichette dei desktop e include una sezione `execution` versionata. Il server e l’esportazione autonoma invocano `workflow(operational=True)`. L’espansione aggiunge finestre, percorsi comuni, condizioni, effetti e vincoli dei campi. La funzione senza argomenti conserva il contratto dei manifest originali. Duplicare il grafo in JavaScript avrebbe mantenuto due elenchi indipendenti di finestre e azioni.

L’interfaccia verifica le condizioni dell’arco prima dell’effetto. Le consultazioni fra finestre indicizzate hanno effetto vuoto. Un cambio di finestra può conservare una bozza. Conferma, annullamento, ritorno e apertura per studio sono azioni distinte. Gli effetti scrivono separatamente codice e fase PEF, stato e cronologia Q-Task o esito dell’esercitazione. Un incarico già lavorato si consulta senza ripetere l’inoltro. Le disposizioni prive di evidenza bancaria rimangono locali e motivate.

Il [catalogo di 366 casi](0075-catalogo-mutui.md) resta immutato. Le quattro varianti operano su copie separate dei casi base. Le prime 48 chiavi restano quelle del lotto di cattura per `workflow(capture_only=True)`. La sessione conserva i casi per chiave nella memoria della pagina. Questa scelta consente di alternare le pratiche senza introdurre nuovi archivi persistenti. Le finestre del simulatore, i documenti sintetici, le segnalazioni e il confronto con le registrazioni non aggiungono classi di riconoscimento né esempi al corpus.

## Conseguenze e verifiche

- Il [registro operativo](../../tools/registro_data_entry.py) e il simulatore usano la stessa espansione. Il confronto visivo e il registro applicano la stessa rettifica in V10. Il registro conserva il titolo di origine.
- [Test del grafo](../../tests/test_data_entry.py) verificano raggiungibilità, requisiti, intervalli, rettifiche, fonti dei cambi di finestra e conservazione delle lacune. [Test del catalogo](../../tests/test_mutui_workbench.py) verificano il contratto dei desktop.
- [Prove nel browser](../../tests/browser/bper_mutui.cjs) coprono il percorso ordinario, i riesami, i blocchi e i rientri. [Prove del confronto](../../tests/test_bper_confronta_mutui.py) distinguono avvertenza di uscita e sospensione.
- La [guida operativa](../processo-operativo-data-entry.md) esplicita quali esiti dipendono da ipotesi e quali dati richiedono verifica manuale. Un nuovo vincolo bancario richiede un riscontro dedicato.
