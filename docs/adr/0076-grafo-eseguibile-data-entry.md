# 0076 — Grafo mutui, passaggio di incarico e fonti video

**Stato** · Proposta implementata. Regole bancarie da validare con MOL  
**Origine** · 17/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0073, 0074

## Motivazione e scelta

Il percorso di analisi e data entry distingue fase e stato PEF, incarico Q-Task, applicativo visibile ed effetto del comando. Il grafo di acquisizione conserva 81 nodi e 233 archi. Il simulatore espande la sezione di esecuzione. Una successione di finestre documenta l’ordine visivo.

## Conseguenze e limiti

Nei nove incarichi nuovi è osservato Checklist → Compilazione PEF. In V10 a 44:29.500 PDCGPC0012A chiede di uscire dalla pratica. La sospensione PEF resta da provare. La 0074 è superata per la gestione delle finestre. Restano valide le fonti della chiusura.

<a id="adr-0076"></a>

## Grafo eseguibile per analisi e data entry

### Problema

La guida conosceva meno finestre dell’interfaccia. Alcuni pulsanti passavano direttamente alla destinazione senza verificare l’arco. Il cambio di pratica cancellava le modifiche locali. Il solo stato di Q-Task non consentiva di ricostruire l’accesso a PEF. Per esempio, V06 mostra ATT con Compilazione PEF e ABB con Attesa delibera. I manifest dei desktop vincolano i nodi, le fonti e gli archi del catalogo esistente.

### Decisione

Il [grafo](../../data/processo-mutui/grafo.json) mantiene le etichette dei desktop e include una sezione `execution` versionata. Il server e l’esportazione autonoma invocano `workflow(operational=True)`. L’espansione aggiunge finestre, percorsi comuni, condizioni, effetti e vincoli dei campi. La funzione senza argomenti conserva il contratto dei manifest originali. Duplicare il grafo in JavaScript avrebbe mantenuto due elenchi indipendenti di finestre e azioni.

L’interfaccia verifica le condizioni dell’arco prima dell’effetto. Le consultazioni fra finestre indicizzate hanno effetto vuoto. Un cambio di finestra può conservare una bozza. Conferma, annullamento, ritorno e apertura per studio sono azioni distinte. Gli effetti scrivono separatamente codice e fase PEF, stato e cronologia Q-Task o esito dell’esercitazione. Un incarico già lavorato si consulta senza ripetere l’inoltro. Le disposizioni prive di evidenza bancaria rimangono locali e motivate.

Il [catalogo di 366 casi](0075-catalogo-mutui.md) resta immutato. Le quattro varianti operano su copie separate dei casi base. Le prime 48 chiavi restano quelle del lotto di cattura per `workflow(capture_only=True)`. La sessione conserva i casi per chiave nella memoria della pagina. Questa scelta consente di alternare le pratiche senza introdurre nuovi archivi persistenti. Le finestre del simulatore, i documenti sintetici, le segnalazioni e il confronto con le registrazioni non aggiungono classi di riconoscimento né esempi al corpus.

### Conseguenze e verifiche

- Il [registro operativo](../../tools/registro_data_entry.py) e il simulatore usano la stessa espansione. Il confronto visivo e il registro applicano la stessa rettifica in V10. Il registro conserva il titolo di origine.
- [Test del grafo](../../tests/test_data_entry.py) verificano raggiungibilità, requisiti, intervalli, rettifiche, fonti dei cambi di finestra e conservazione delle lacune. [Test del catalogo](../../tests/test_mutui_workbench.py) verificano il contratto dei desktop.
- [Prove nel browser](../../tests/browser/bper_mutui.cjs) coprono il percorso ordinario, i riesami, i blocchi e i rientri. [Prove del confronto](../../tests/test_bper_confronta_mutui.py) distinguono avvertenza di uscita e sospensione.
- La [guida operativa](../processo-operativo-data-entry.md) esplicita quali esiti dipendono da ipotesi e quali dati richiedono verifica manuale. Un nuovo vincolo bancario richiede un riscontro dedicato.

<a id="adr-0073"></a>

## Distinguere il processo mutui dalle viste da acquisire

Le nove viste di cattura restano un sottoinsieme del processo. I primi 800 desktop riutilizzano 48 chiavi in 12 famiglie. Le immagini consultabili o congelate conservano la provenienza nel [manifest comune](../../data/desktop-multiapp/README.md). Word è un distrattore sperimentale. Le finestre 5250 di FICS simulate non provano che ogni comando sia comparso nei filmati.

<a id="adr-0074"></a>

## Chiusura del data entry e confronto con le registrazioni

Per le finestre prevale il grafo eseguibile descritto sopra.

### Problema

Nell'emulatore il passaggio da Checklist a Compilazione PEF consentiva di saltare la nota e l'imbarco del report. Lo stesso pulsante Documenti portava al fascicolo PEF. Nei filmati i due archivi hanno ruoli diversi. V01 00:42:11–00:43:51 e V07 00:48:05–00:49:08 mostrano il lavoro finale dell'operatore. Gli intervalli consentono di verificare la sequenza, senza rivelare le regole del servizio remoto.

### Decisione

Il percorso F3 mantiene separati il fascicolo consultato in PEF, i dati modificabili, le note dell'incarico e i documenti Q-Task. Il selettore della guida apre una vista senza produrre l'effetto di un'azione. Il pulsante di transizione usa il medesimo controllo anche dalla guida.

Per l'esercitazione si richiedono la copia della nota, una matrice aggiornata, il tipo di allegato e l'attributo coerenti col caso. La corrispondenza del file si controlla localmente sui byte dell'Excel esportato dalla sessione. Questo criterio riproducibile rifiuta anche un Excel risalvato con metadati differenti. Un salvataggio dei dati invalida la matrice. La cronologia mostra l'esito Q-Task lasciando invariato lo stato PEF. La decisione creditizia rimane esterna.

Conservare il solo CSV avrebbe eliminato il gesto di selezione e imbarco dell'Excel. Un servizio di caricamento avrebbe introdotto persistenza e trasmissione di dati superflue. Il file è invece un foglio OOXML locale con celle di testo. Le scritture riguardano il caso sintetico in memoria e il download scelto dall'operatore.

### Conseguenze e verifiche

- Il salto di pagina, il reset di un caso, il caricamento interattivo e le catture ferme restano distinguibili. I test in [bper_mutui.cjs](../../tests/browser/bper_mutui.cjs) esercitano anche matrice alterata, modifica successiva, attributo, PDF, filtri, tastiera e transizione finale.
- L'[indice di confronto](../processo-operativo-data-entry.md#confronto-con-le-registrazioni) presenta l'abbinamento alla simulazione come proposta. [I test del confronto](../../tests/test_bper_confronta_mutui.py) verificano l'aggancio temporale e impediscono di scegliere la pagina in base allo scarto più favorevole.
- Un video è una fonte riservata. Le registrazioni, le miniature e le pagine storiche rimangono fuori dal corpus dei modelli. Nessuna nuova classe di riconoscimento automatico o cattura viene introdotta.
