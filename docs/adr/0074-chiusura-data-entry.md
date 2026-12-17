# 0074 — Chiusura del data entry e confronto con le registrazioni

Proposta del 17 dicembre 2026. Integra [0073](0073-grafo-mutui-e-desktop.md). La [0076](0076-grafo-eseguibile-data-entry.md) supera la parte relativa alla gestione delle finestre.

Gli 81 nodi e 233 archi descritti qui restano il riferimento per le catture. Il simulatore e l’esportazione HTML usano il grafo operativo esteso a 104 nodi e 857 archi. Restano validi per l’esercitazione i controlli sulla nota, sulla matrice e sull’inoltro descritti di seguito.

## Problema

Nell'emulatore il passaggio da Checklist a Compilazione PEF consentiva di saltare la nota e l'imbarco del report. Lo stesso pulsante Documenti portava al fascicolo PEF. Nei filmati i due archivi hanno ruoli diversi. V01 00:42:11–00:43:51 e V07 00:48:05–00:49:08 mostrano il lavoro finale dell'operatore. Gli intervalli consentono di verificare la sequenza, senza rivelare le regole del servizio remoto.

## Decisione

Il percorso F3 mantiene separati il fascicolo consultato in PEF, i dati modificabili, le note dell'incarico e i documenti Q-Task. Le finestre aggiuntive sono stati locali dell'interfaccia. Il grafo versionato continua a descrivere 81 nodi e 233 archi. Il selettore della guida apre una vista senza produrre l'effetto di un'azione. Il pulsante di transizione usa il medesimo controllo anche dalla guida.

Per l'esercitazione si richiedono la copia della nota, una matrice aggiornata, il tipo di allegato e l'attributo coerenti col caso. La corrispondenza del file si controlla localmente sui byte dell'Excel esportato dalla sessione. Questo criterio riproducibile rifiuta anche un Excel risalvato con metadati differenti. Un salvataggio dei dati invalida la matrice. La cronologia mostra l'esito Q-Task lasciando invariato lo stato PEF. La decisione creditizia rimane esterna.

Conservare il solo CSV avrebbe eliminato il gesto di selezione e imbarco dell'Excel. Un servizio di caricamento avrebbe introdotto persistenza e trasmissione di dati superflue. Il file è invece un foglio OOXML locale con celle di testo. Le scritture riguardano il caso sintetico in memoria e il download scelto dall'operatore.

## Conseguenze e verifiche

- Il salto di pagina, il reset di un caso, il caricamento interattivo e le catture ferme restano distinguibili. I test in [bper_mutui.cjs](../../tests/browser/bper_mutui.cjs) esercitano anche matrice alterata, modifica successiva, attributo, PDF, filtri, tastiera e transizione finale.
- L'[indice di confronto](../processo-operativo-data-entry.md#confronto-con-le-registrazioni) presenta l'abbinamento alla simulazione come proposta. [I test del confronto](../../tests/test_bper_confronta_mutui.py) verificano l'aggancio temporale e impediscono di scegliere la pagina in base allo scarto più favorevole.
- Un video è una fonte riservata. Le registrazioni, le miniature e le pagine storiche rimangono fuori dal corpus dei modelli. Nessuna nuova classe di riconoscimento automatico o cattura viene introdotta.
