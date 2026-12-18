# 0079 — Mappa dell’operatore e grafo operativo

**Decisione del 18 dicembre 2026 per la beta PEF.** Integra [0043](0043-stato-pratica-e-blocco-cattura.md) e precisa il rapporto con [0073](0073-grafo-mutui-e-desktop.md).

## Motivo

Chi lavora la pratica deve sapere dove si trova e che cosa fare adesso. Per dare quel suggerimento, il programma deve distinguere anche due viste della stessa tabella, un tooltip facoltativo, un ritorno e una nuova acquisizione. Mostrare ogni variante come una tappa rende difficile orientarsi. Fondere le varianti nel motore farebbe perdere i requisiti della singola lettura.

## Decisione

Conservare [entrambi i grafi](../navigazione-edge.md#i-due-grafi-della-pratica). Il programma mantiene la responsabilità delle transizioni e dell’avanzamento. La Mappa ricava una proiezione in sola lettura.

1. Il simulatore e il registro usano il [grafo mutui](../../data/processo-mutui/grafo.json) con le sue condizioni, azioni, alternative e fonti. Le corrispondenze con la cattura sono espresse da `screen`. La beta opera sul solo [workflow PEF installato](../../src/edge-agent/assets/workflow.json). L’esistenza di un nodo nel simulatore non autorizza una cattura.
2. Nel client, [il motore](../../src/edge-agent/screen_workflow.py) e [la navigazione](../../src/edge-agent/capture_navigation.py) conservano le nove viste, la pratica, i requisiti, la disponibilità e il prossimo passo. Una visita osservata e una lettura attribuita e valida hanno effetti diversi.
3. La [Mappa](../../src/edge-agent/ui/process_map.py) raggruppa le viste dello stesso applicativo per posizione nel workflow, usando scheda applicativa, voce del Navigatore e scheda interna. Il nome della prima vista identifica la tappa. Proiettare gli estremi di ciascun arco sulle rispettive tappe, omettere i passaggi interni e unire i duplicati. Mostrare una freccia doppia solo quando sono presenti i due versi. Il dettaglio conserva gli archi originali.
4. Il bordo indica la posizione corrente. Il riepilogo conta le viste di base acquisite. Una vista facoltativa non sostituisce una base mancante. La copertura delle basi non attesta che la pratica sia esportabile. La schermata corrente, la cronologia e il suggerimento del motore conservano la vista precisa.

## Verifica

Confrontare [Mappa e dettaglio](../../tests/test_process_map.py) durante la stessa visita. Se manca p2, p1 e p3 insieme lasciano incompleta la tappa dei risultati. Se il lettore precisa p5 come p8, il nome della visita cambia e la tappa resta Fidi. Passare alla vista dettagliata e tornare alla sintesi deve conservare cronologia, suggerimento, copertura e stato della pratica. Il collaudo Windows resta separato.
