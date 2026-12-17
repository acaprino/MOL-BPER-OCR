# Atlante del processo mutui

Apri [indice.html](indice.html) dalla copia locale del repository. Servono anche le cartelle adiacenti dei due lotti. Nel browser puoi scegliere gli MP4 originali da `data/recordings`. I file vengono letti sul dispositivo. I link al simulatore usano `127.0.0.1:8765`, con i [comandi di avvio](../../bper-emulator/README.md).

1. In **Grafo** scegli *Messaggio di stato*. A sinistra trovi la provenienza e a destra le azioni successive. Apri V05 a 00:06:23.375 per controllare un caso ABB. Espandi *Elenco pratiche* per vedere le chiavi e i controlli suggeriti.
2. In **Tutti i passaggi** cerca `check>compile` per vedere i riscontri dei due stati in otto video. Il passaggio a Compilazione PEF richiede che si stia seguendo lo stesso incarico.
3. In **Cronologia video** scegli V08 e `p1`. Gli intervalli sono stime. Confronta le letture puntuali in **Pratiche osservate** per C20. Il passaggio ATT → LAV riguarda la stessa pratica in fase IST.
4. In **Schermate** scegli il nodo `note_open` oppure l’applicativo Word e un gruppo di dati. Apri una miniatura a piena risoluzione. In *Metadati e fonti* trovi le indicazioni di provenienza. Il pulsante di simulazione richiama la pratica sintetica in una finestra di dimensione libera.

## Contenuto e affidabilità

| File | Significato |
|---|---|
| [grafo.json](grafo.json) | 81 nodi, 233 archi, 21 sezioni, 269 chiavi, dizionario dei filmati, riscontri e regole di confronto proposte. Il simulatore legge direttamente questo file. |
| [cronologia.csv](cronologia.csv) | Tutti i 4.469 intervalli degli 11 video rigenerati da [`../recordings-index-v1/intervalli.csv`](../recordings-index-v1/intervalli.csv): unisce confini a 16 fps (`primo_frame`, `ultimo_frame`), nodi candidati del grafo (`3.678` con candidato, `791` transizioni/OS/incerti) e le 4 colonne di verifica multimodale audio + 1080p (`pratica`, `bucket_verificato`, `schermata_verificata`, `stato_verifica`). |
| [riscontro-campi.csv](riscontro-campi.csv) | 269 righe. Nodi da confrontare, destinazione, controllo ed evidenze della sezione. Il percorso proposto può richiedere più documenti e non dimostra l’uso degli appunti o l’obbligatorietà di un campo. |
| [schermate.csv](schermate.csv) e [manifest.jsonl](manifest.jsonl) | Indice comune di 1.000 schermate: 800 [desktop nativi](../mutui-desktop-v1/README.md) e 200 [desktop multiapplicativi di robustezza (v1 + v2)](../desktop-multiapp/README.md). Percorsi relativi a questa directory. Le immagini restano nel lotto di origine. |
| [Registro](../recordings-index-v1/README.md) | 11 schede, 149 riscontri puntuali, identificativi pseudonimi, chiavi di sezione, elenco applicativi, passaggi e indici per fotogramma. |

Il grafo parte da `qsearch`. I 74 nodi del processo sono raggiungibili tenendo conto delle alternative disponibili fra pratiche diverse. Sette nodi esterni forniscono esempi negativi. `role` separa attività operative, strumenti di supporto, fasi successive e situazioni esterne. `screen` indica una delle nove viste di acquisizione. Il valore nullo esclude lo scatto del catalogo. Il campo `scope` distingue un riscontro di pagina, un riscontro di contesto e la sola simulazione. `sources` contiene identificativi `Vnn@hh:mm:ss.mmm` o percorsi alle schermate storiche. L’orario diventa un nome di file tramite `videos`. `observations` contiene il numero del fotogramma, i secondi e il contenuto del riscontro.

Ogni arco specifica origine, destinazione, azione, condizione, effetto ed evidenza. In 230 casi `simulato` identifica un collegamento operativo proposto. Gli altri tre hanno evidenza puntuale per una sequenza documentale, due stati PEF della stessa pratica o gli esiti in Q-Task. Il gesto intermedio può comunque essere ricostruito. Gli [intervalli](../recordings-index-v1/intervalli.csv) e i [passaggi temporali](../recordings-index-v1/passaggi.csv) restano consultabili separatamente. Una successione di fotogrammi non basta a stabilire un rapporto di causa.

Le 31 righe `qtask` riguardano 23 pratiche riconoscibili, con più righe per i cambi di stato. `pef` raccoglie 34 letture. Stati e fasi non documentati restano vuoti. Le [dodici famiglie di esempio](../../docs/processo-mutui.md) spiegano come esercitare il simulatore. Word è un caso esterno. Le nove pagine FICS derivano dai riferimenti storici 11–19.

## Rigenerazione

Aggiornare il grafo e, se serve, il catalogo sintetico in `bper-emulator/mutui.py`. Per variazioni dell’interfaccia rigenerare anche il [lotto](../mutui-desktop-v1/README.md). Dalla radice del progetto `python -m tools.index_mutui` verifica i PNG, le geometrie, le etichette, la copertura e i gruppi, poi riscrive indici, CSV, pagina locale ed esempi del trainer. Il modello della pagina è `tools/mutui-index.html`. Il grafo e i due manifest di origine sono input, non sono rigenerati dal comando.

Il manifest comune serve per consultazione. Per l’addestramento usare soltanto [examples.jsonl](../mutui-desktop-v1/examples.jsonl). La raccolta [desktop-multiapp](../desktop-multiapp/README.md) (`v1` + `v2`) rimane fisicamente separata dal training per la sola verifica di robustezza.
