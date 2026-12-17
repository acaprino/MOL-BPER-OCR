# Atlante del processo mutui

**Il [percorso operativo](../../docs/processo-operativo-data-entry.md) comprende 104 nodi e 857 archi.** Il simulatore e il registro espandono la sezione `execution` con `workflow(operational=True)`. L’atlante e i manifest di cattura mantengono la proiezione originaria a 81 nodi e 233 archi. Le quantità relative all’atlante riportate sotto si riferiscono a quella proiezione.

Le 23 finestre aggiuntive comprendono 14 viste prima dichiarate dall’interfaccia, tre avvisi o schermate tecniche e sei pannelli di verifica ed esito. Sette controlli esterni restano fuori dalla navigazione operativa. I 97 passi raggiungibili comprendono anche 15 viste successive. Apri il [registro operativo](registro.html) nella copia locale. Per rigenerarlo separatamente esegui `python -m tools.registro_data_entry`.

I collegamenti operativi includono 715 proposte simulate, 139 cambi di finestra da sequenze indicizzate e 3 archi con riferimenti puntuali espliciti. `switches` conserva la bozza senza applicare scritture. La scheda **Cambi** ne elenca i riscontri temporali e isola le successioni prive di collegamento diretto. `requirements` classifica le 269 chiavi, `local_fields` descrive i controlli aggiuntivi e `channels` distingue le alternative. Vedere [ADR 0076](../../docs/adr/0076-grafo-eseguibile-data-entry.md).

Apri [indice.html](indice.html) dalla copia locale del repository. Servono anche le cartelle adiacenti dei due lotti. Nel browser puoi scegliere gli MP4 originali da `data/recordings`. I file vengono letti sul dispositivo. I link al simulatore usano `127.0.0.1:8765`, con i [comandi di avvio](../../bper-emulator/README.md).

1. In **Percorso passo-passo** scegli una delle 5 tipologie principali (preselezionata `mutui-001`, 9 viste su 9) e scorri i passi con **Passo successivo →** o con i tasti `←` / `→`. Ogni passo indica subito se Edge Agent scatta (`● EDGE AGENT SCATTA QUI`) oppure se è una vista da non acquisire.
2. In **Le 9 viste catturate da Edge Agent** vedi su un'unica griglia `p1`–`p9` quali pagine sono attive nella pratica scelta, quanti dati estraggono e un desktop d'esempio cliccabile.
3. In **Video e cronologia** scegli `V08` e `p1` (o `V12` per il collaudo di zoom `25%–500%` e `PEF 2.0` fuori iframe) e confronta le letture puntuali delle pratiche osservate (`C01`–`C23`).
4. In **1.000 Schermate** e **Grafo completo (81 nodi)** filtra per nodo (`note_open`), applicativo (`Word`), lotto o split ed esplora gli archi e le transizioni avanzate.

## Contenuto e affidabilità

| File | Significato |
|---|---|
| [registro.html](registro.html) | Passi, archi, campi, 22 controlli, esercizi e varianti. Le schede Riletture, Cambi e Senza analogo isolano le fonti puntuali e i limiti. Ogni selezione è esportabile in CSV. |
| [catalogo.csv](catalogo.csv) | [366 esercizi del percorso mutui](../../docs/catalogo-mutui.md) con chiavi di ricerca, condizioni, eccezioni ed esiti. |
| [casi.jsonl](casi.jsonl) | Una pratica per riga con dati iniziali, percorso, trascrizioni e matrice attesa. |
| [copertura.json](copertura.json) | Versione, seme, SHA-256 dei casi e conteggi per asse. |
| [grafo.json](grafo.json) | 81 nodi, 233 archi, 21 sezioni, 269 chiavi, dizionario dei 12 filmati (`V01`–`V12`), riscontri e regole di confronto proposte. Il simulatore legge direttamente questo file. |
| [cronologia.csv](cronologia.csv) | Tutti i 4.478 intervalli dei 12 video rigenerati da [`../recordings-index/intervalli.csv`](../recordings-index/intervalli.csv): unisce confini a 16 fps (`primo_frame`, `ultimo_frame`), nodi candidati del grafo (`3.683` con candidato, `795` transizioni/OS/incerti) e le 4 colonne di verifica multimodale audio + 1080p (`pratica`, `bucket_verificato`, `schermata_verificata`, `stato_verifica`). |
| [riscontro-campi.csv](riscontro-campi.csv) | 269 righe. Nodi da confrontare, destinazione, controllo, evidenze della sezione, `requisito` e `applicabilita` nell’esercizio. Il percorso proposto può richiedere più documenti e non dimostra l’uso degli appunti o l’obbligatorietà di un campo. |
| [schermate.csv](schermate.csv) e [manifest.jsonl](manifest.jsonl) | Indice comune di 1.000 schermate: 800 [desktop nativi](../mutui-desktop/README.md) e 200 [desktop multiapplicativi di robustezza (v1 + v2)](../desktop-multiapp/README.md). Percorsi relativi a questa directory. Le immagini restano nel lotto di origine. |
| [Registro](../recordings-index/README.md) | 12 schede (`V01`–`V12`), 155 riscontri puntuali, identificativi pseudonimi, chiavi di sezione, elenco applicativi, passaggi e indici per fotogramma. |

Il grafo parte da `qsearch`. I 74 nodi del processo sono raggiungibili tenendo conto delle alternative disponibili fra pratiche diverse. Sette nodi esterni forniscono esempi negativi. `role` separa attività operative, strumenti di supporto, fasi successive e situazioni esterne. `screen` indica una delle nove viste di acquisizione. Il valore nullo esclude lo scatto del catalogo. Il campo `scope` distingue un riscontro di pagina, un riscontro di contesto e la sola simulazione. `sources` contiene identificativi `Vnn@hh:mm:ss.mmm` o percorsi alle schermate storiche. L’orario diventa un nome di file tramite `videos`. `observations` contiene il numero del fotogramma, i secondi e il contenuto del riscontro.

Ogni arco specifica origine, destinazione, azione, condizione, effetto ed evidenza. In 230 casi `simulato` identifica un collegamento operativo proposto. Gli altri tre hanno evidenza puntuale per una sequenza documentale, due stati PEF della stessa pratica o gli esiti in Q-Task. Il gesto intermedio può comunque essere ricostruito. Gli [intervalli](../recordings-index/intervalli.csv) e i [passaggi temporali](../recordings-index/passaggi.csv) restano consultabili separatamente. Una successione di fotogrammi non basta a stabilire un rapporto di causa.

Le 32 righe `qtask` riguardano 23 pratiche riconoscibili. Alle 31 letture aggregate dell’indice OCR si aggiunge la testata di C19 in V07 a 00:49:06.000. `pef` raccoglie 35 letture (inclusa `V12`). Stati e fasi non documentati restano vuoti. Le [dodici famiglie di esempio](../../docs/processo-mutui.md) spiegano come esercitare il simulatore. Word è un caso esterno. Le nove pagine FICS derivano dai riferimenti storici 11–19.

## Rigenerazione

Aggiornare il grafo e, se serve, il catalogo sintetico in `bper-emulator/mutui.py`. Per variazioni dell’interfaccia rigenerare anche il [lotto](../mutui-desktop/README.md). Dalla radice del progetto `python -m tools.index_mutui` verifica i PNG, le geometrie, le etichette, la copertura e i gruppi, poi riscrive indici, CSV, pagina locale ed esempi del trainer. I modelli HTML in `tools/` sono `mutui-index.html` per l’atlante, `recordings-index.html` per il player e `registro_data_entry.html` per il registro. Il grafo e i due manifest di origine sono input, non sono rigenerati dal comando.

Il manifest comune serve per consultazione. Per l’addestramento usare soltanto [examples.jsonl](../mutui-desktop/examples.jsonl). La raccolta [desktop-multiapp](../desktop-multiapp/README.md) (`v1` + `v2`) rimane fisicamente separata dal training per la sola verifica di robustezza.
