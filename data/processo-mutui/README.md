# Atlante del processo mutui

Apri [indice.html](indice.html) dalla copia locale del repository. Servono anche le cartelle adiacenti dei due lotti. Nel browser puoi scegliere gli MP4 originali da `data/recordings`. I file vengono letti sul dispositivo. I link al simulatore usano `127.0.0.1:8765`, con i [comandi di avvio](../../bper-emulator/README.md).

1. In **Percorso passo-passo** scegli una delle 5 tipologie principali (preselezionata `mutui-001`, 9 viste su 9) e scorri i passi con **Passo successivo →** o con i tasti `←` / `→`. Ogni passo indica subito se Edge Agent scatta (`● EDGE AGENT SCATTA QUI`) oppure se è una vista da non acquisire.
2. In **Le 9 viste catturate da Edge Agent** vedi su un'unica griglia `p1`–`p9` quali pagine sono attive nella pratica scelta, quanti dati estraggono e un desktop d'esempio cliccabile.
3. In **Video e cronologia** scegli `V08` e `p1` (o `V12` per il collaudo di zoom `25%–500%` e `PEF 2.0` fuori iframe) e confronta le letture puntuali delle pratiche osservate (`C01`–`C23`).
4. In **1.000 Schermate** e **Grafo completo (81 nodi)** filtra per nodo (`note_open`), applicativo (`Word`), lotto o split ed esplora gli archi e le transizioni avanzate.

## Pratiche PEF per esercitarsi

In **Percorso passo-passo** espandi **Pratiche PEF per esercitarsi**. Cerca ad esempio `V06 ABB`, `CONSAP` o `89000024`. Il pulsante del video posiziona il lettore all’inizio della pratica. Il collegamento accanto apre il caso con la guida sul server locale alla porta 8765. Per V12 apre direttamente la pagina delle note senza la cornice PEF 3.0.

Il [catalogo delle esercitazioni](pratiche-pef.csv) usa gli intervalli complessivi di 23 lavorazioni o riesami e di una consultazione tecnica. Le colonne `video`, `inizio`, `fine` ed `esito` si riferiscono a questi episodi. Per trovare le singole apparizioni di una schermata usa [cronologia.csv](cronologia.csv). Le altre 24 righe esplorano combinazioni di catalogo con queste quattro colonne vuote. Il codice `fido_pef` è quello che appare nel dettaglio PEF, quando disponibile. Può differire dal valore `fido` previsto nei dati aggiuntivi.

## Contenuto e affidabilità

| File | Significato |
|---|---|
| [collaudo-pef.jsonl](collaudo-pef.jsonl) | 240 casi sintetici `pef-049`–`pef-288`. Ogni riga riporta la variante di partenza, il percorso locale, i soggetti, le unità immobiliari, la richiesta, le linee attese, il controllo e il risultato previsto. Il modello identifica un esercizio, senza attribuzione a un video. |
| [pratiche-pef.csv](pratiche-pef.csv) | 48 esercitazioni con profili, beni, fidi, garanzie, rete, stato iniziale PEF e stato dell’incarico. Dati personali e importi sono sintetici. Nessuna assegnazione alle partizioni DINOv3. |
| [grafo.json](grafo.json) | 81 nodi, 233 archi, 21 sezioni, 269 chiavi, dizionario dei 12 filmati (`V01`–`V12`), riscontri e regole di confronto proposte. Il simulatore legge direttamente questo file. |
| [cronologia.csv](cronologia.csv) | Tutti i 4.478 intervalli dei 12 video rigenerati da [`../recordings-index/intervalli.csv`](../recordings-index/intervalli.csv): unisce confini a 16 fps (`primo_frame`, `ultimo_frame`), nodi candidati del grafo (`3.683` con candidato, `795` transizioni/OS/incerti) e le 4 colonne di verifica multimodale audio + 1080p (`pratica`, `bucket_verificato`, `schermata_verificata`, `stato_verifica`). |
| [riscontro-campi.csv](riscontro-campi.csv) | 269 righe. Nodi da confrontare, destinazione, controllo ed evidenze della sezione. Il percorso proposto può richiedere più documenti e non dimostra l’uso degli appunti o l’obbligatorietà di un campo. |
| [schermate.csv](schermate.csv) e [manifest.jsonl](manifest.jsonl) | Indice comune di 1.000 schermate: 800 [desktop nativi](../mutui-desktop/README.md) e 200 [desktop multiapplicativi di robustezza (v1 + v2)](../desktop-multiapp/README.md). Percorsi relativi a questa directory. Le immagini restano nel lotto di origine. |
| [Registro](../recordings-index/README.md) | 12 schede (`V01`–`V12`), 155 riscontri puntuali, identificativi pseudonimi, chiavi di sezione, elenco applicativi, passaggi e indici per fotogramma. |

Il grafo parte da `qsearch`. I 74 nodi del processo sono raggiungibili tenendo conto delle alternative disponibili fra pratiche diverse. Sette nodi esterni forniscono esempi negativi. `role` separa attività operative, strumenti di supporto, fasi successive e situazioni esterne. `screen` indica una delle nove viste di acquisizione. Il valore nullo esclude lo scatto del catalogo. Il campo `scope` distingue un riscontro di pagina, un riscontro di contesto e la sola simulazione. `sources` contiene identificativi `Vnn@hh:mm:ss.mmm` o percorsi alle schermate storiche. L’orario diventa un nome di file tramite `videos`. `observations` contiene il numero del fotogramma, i secondi e il contenuto del riscontro.

Ogni arco specifica origine, destinazione, azione, condizione, effetto ed evidenza. In 230 casi `simulato` identifica un collegamento operativo proposto. Gli altri tre hanno evidenza puntuale per una sequenza documentale, due stati PEF della stessa pratica o gli esiti in Q-Task. Il gesto intermedio può comunque essere ricostruito. Gli [intervalli](../recordings-index/intervalli.csv) e i [passaggi temporali](../recordings-index/passaggi.csv) restano consultabili separatamente. Una successione di fotogrammi non basta a stabilire un rapporto di causa.

Le 31 righe `qtask` riguardano 23 pratiche riconoscibili, con più righe per i cambi di stato. `pef` raccoglie 35 letture (inclusa `V12`). Stati e fasi non documentati restano vuoti. Le [dodici famiglie di esempio](../../docs/processo-mutui.md) spiegano come esercitare il simulatore. Word è un caso esterno. Le nove pagine FICS derivano dai riferimenti storici 11–19.

## Rigenerazione

Per aggiornare il collaudo, modifica `bper-emulator/pef_scenarios.py` e rigenera il registro dalla radice con `python bper-emulator/pef_exercises.py`. Per allineare l’atlante esegui `python -m tools.index_mutui`. Il generatore usa dati sintetici e mantiene il numero di ciascuna variante riproducibile.

Aggiornare il grafo e, se serve, il catalogo sintetico in `bper-emulator/mutui.py`. Per variazioni dell’interfaccia rigenerare anche il [lotto](../mutui-desktop/README.md). Dalla radice del progetto `python -m tools.index_mutui` verifica i PNG, le geometrie, le etichette, la copertura e i gruppi, poi riscrive indici, CSV, pagina locale ed esempi del trainer. Il modello della pagina è `tools/mutui-index.html`. Il grafo e i due manifest di origine sono input, non sono rigenerati dal comando.

Il manifest comune serve per consultazione. Per l’addestramento usare soltanto [examples.jsonl](../mutui-desktop/examples.jsonl). La raccolta [desktop-multiapp](../desktop-multiapp/README.md) (`v1` + `v2`) rimane fisicamente separata dal training per la sola verifica di robustezza.
