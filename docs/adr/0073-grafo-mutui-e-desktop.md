# 0073 — Distinguere il processo mutui dalle viste da acquisire

Proposta del 16 dicembre 2026. Integra [0044](0044-corpus-emulatore-hd.md), [0068](0068-corpus-genai-multi-applicativo.md) e [0071](0071-la-testa-decide-lo-scatto.md).

## Problema

Un operatore trascrive in Q-Task dati che compaiono anche in PEF. Può farlo in una finestra sopra un documento. La stessa applicazione di supporto può apparire fuori dal processo. Una riga PEF e l’incarico collegato possono trovarsi in stati differenti. Un’unica etichetta per lo schermo non esprime queste distinzioni.

## Decisione

Il [grafo](../../data/processo-mutui-v1/grafo.json) identifica pagine e varianti, operazioni condizionali, effetti e fonti. I riscontri puntuali e i candidati degli intervalli automatici hanno ruoli diversi. Una lettura prima e una dopo documentano gli esiti, mentre un comando non visibile resta una ricostruzione. I collegamenti per i 269 campi sono controlli proposti. La fonte di una sezione può lasciare incerti sia il singolo valore sia la sua obbligatorietà.

Il [simulatore](../../bper-emulator/README.md) legge il grafo in una modalità esplicita, separata dal catalogo SQLite. La pratica selezionata porta dati sintetici coerenti tra applicativi e stati separati. La guida permette il salto a una pagina senza applicare un cambio di stato. Le transizioni operative applicano gli effetti. Il sistema reale di autorizzazione, le chiamate ai servizi e le decisioni creditizie restano fuori dalla ricostruzione.

Il [lotto nativo](../../data/mutui-desktop-v1/README.md) conserva separatamente appartenenza al processo, applicazione di primo piano, grafo, stato PEF, incarico e stato visivo. Per il trainer attuale, la classe e il rettangolo riguardano il catalogo PEF. L’immagine di ingresso è sempre il monitor intero. I riquadri del simulatore servono a definire gli obiettivi e a misurare la localizzazione. Nessun cambiamento ai pesi, al catalogo delle nove viste o alla politica dello scatto.

Scartata la fusione fisica con i 100 esempi di robustezza. Le pratiche note del lotto storico renderebbero ambiguo il controllo. L’indice aggregato mantiene i collegamenti ai due lotti e gli usi distinti. I fotogrammi originali restano solo tra le fonti.

## Verifica e limiti

- `tests/test_mutui_workbench.py` esercita raggiungibilità, riscontri, stati indipendenti, intervalli incerti, copertura dei campi, separazione per pratica e ingresso del trainer.
- `tests/browser/bper_mutui.cjs` esercita le azioni nel browser, incluse seconda tabella, vincoli sul motivo, selezione del Fondo, note, Scheda Privati, filtri, contatti e immobili, matrice modificata e scelta 30 del terminale.
- `python -m tools.index_mutui` rilegge entrambe le collezioni e verifica integrità, geometrie e classi. Le schermate del controllo condividono grafica e famiglie con l’addestramento. La prova finale sul client deve comprendere ambienti e risoluzioni estranei alla generazione.
