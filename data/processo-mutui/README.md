# Atlante del processo mutui

**Il [percorso operativo](../../docs/processo-operativo-data-entry.md) comprende 104 nodi e 857 archi.** Il simulatore e il registro espandono la sezione `execution` con `workflow(operational=True)`. L’atlante e il manifest di cattura mantengono la proiezione originaria a 81 nodi e 233 archi. Le quantità relative all’atlante riportate sotto si riferiscono a quella proiezione.

Le 23 finestre aggiuntive comprendono 14 viste prima dichiarate dall’interfaccia, tre avvisi o schermate tecniche e sei pannelli di verifica ed esito. Sette controlli esterni restano fuori dalla navigazione operativa. I 97 passi raggiungibili comprendono anche 15 viste successive. Apri il [registro operativo](registro.html) nella copia locale. Per rigenerarlo separatamente esegui `python -m tools.registro_data_entry`.

I collegamenti operativi includono 715 proposte simulate, 139 cambi di finestra da sequenze indicizzate e 3 archi con riferimenti puntuali espliciti. `switches` conserva la bozza senza applicare scritture. La scheda **Cambi** ne elenca i riscontri temporali e isola le successioni prive di collegamento diretto. `requirements` classifica le 269 chiavi, `local_fields` descrive i controlli aggiuntivi e `channels` distingue le alternative. Vedere [ADR 0073](../../docs/adr/0073-grafo-mutui-e-desktop.md).

Apri [indice.html](indice.html) dalla copia locale del repository. Servono anche le immagini in `../desktop-multiapp/immagini/`. Nel browser puoi scegliere gli MP4 originali da `data/recordings`. I file vengono letti sul dispositivo. I link al simulatore usano `127.0.0.1:8765`, con i [comandi di avvio](../../bper-emulator/README.md).

1. In **Percorso passo-passo** scegli una delle 5 tipologie principali (preselezionata `mutui-001`, 9 viste su 9) e scorri i passi con **Passo successivo →** o con i tasti `←` / `→`. Ogni passo indica subito se Edge Agent scatta (`● EDGE AGENT SCATTA QUI`) oppure se è una vista da non acquisire.
2. In **Le 9 viste catturate da Edge Agent** vedi su un'unica griglia `p1`–`p9` quali pagine sono attive nella pratica scelta, quanti dati estraggono e un desktop d'esempio cliccabile.
3. In **Video e cronologia** scegli `V08` e `p1` (o `V12` per il collaudo di zoom `25%–500%` e `PEF 2.0` fuori iframe) e confronta le letture puntuali delle pratiche osservate (`C01`–`C23`).
4. In **4.165 schermate** e **Grafo completo (81 nodi)** filtra per nodo (`note_open`), applicativo (`Word`) o split ed esplora gli archi e le transizioni avanzate.

## Contenuto e affidabilità

| File | Significato |
|---|---|
| [registro.html](registro.html) | Passi, archi, campi, 22 controlli, esercizi e varianti. Le schede Riletture, Cambi e Senza analogo isolano le fonti puntuali e i limiti. Ogni selezione è esportabile in CSV. |
| [catalogo.csv](catalogo.csv) | [366 esercizi del percorso mutui](../../bper-emulator/README.md#catalogo-dei-366-esercizi) con chiavi di ricerca, condizioni, eccezioni ed esiti. |
| [casi.jsonl](casi.jsonl) | Una pratica per riga con dati iniziali, percorso, trascrizioni e matrice attesa. |
| [copertura.json](copertura.json) | Versione, seme, SHA-256 dei casi e conteggi per asse. |
| [Matrice P0 in Excel](copertura-P0.xlsx) · [Dati P0](copertura-p0.json) | Confronto tra esercizi mutui, esercizi PEF, SQLite e profili desktop di addestramento. Include le 45 chiavi di estrazione, i 269 requisiti di processo, le viste e le dimensioni delle finestre. |
| [grafo.json](grafo.json) | 81 nodi, 233 archi, 21 sezioni, 269 chiavi, dizionario dei 12 filmati (`V01`–`V12`), riscontri e regole di confronto proposte. Il simulatore legge direttamente questo file. |
| [cronologia.csv](cronologia.csv) | Tutti i 4.478 intervalli dei 12 video rigenerati da [`../recordings-index/intervalli.csv`](../recordings-index/intervalli.csv): unisce confini a 16 fps (`primo_frame`, `ultimo_frame`), nodi candidati del grafo (`3.683` con candidato, `795` transizioni/OS/incerti) e le 4 colonne di verifica multimodale audio + 1080p (`pratica`, `bucket_verificato`, `schermata_verificata`, `stato_verifica`). |
| [riscontro-campi.csv](riscontro-campi.csv) | 269 righe. Nodi da confrontare, destinazione, controllo, evidenze della sezione, `requisito` e `applicabilita` nell’esercizio. Il percorso proposto può richiedere più documenti e non dimostra l’uso degli appunti o l’obbligatorietà di un campo. |
| [schermate.csv](schermate.csv) | Proiezione delle 4.165 righe del [manifest unico](../desktop-multiapp/manifest.jsonl). Percorsi relativi a questa directory. L’[atlante desktop](../desktop-multiapp/indice.html) offre filtri, annotazioni e campi. |
| [Registro](../recordings-index/README.md) | 12 schede (`V01`–`V12`), 155 riscontri puntuali, identificativi pseudonimi, chiavi di sezione, elenco applicativi, passaggi e indici per fotogramma. |

### Come usare la matrice P0

L'Excel fotografa i dati di `95cb19d`. In **Confronti** filtra per **Configurazione** e **Assente**, poi cerca gli ID in **Pratiche** e **Controlli**. Per esempio, `mutui-158` ha quattro righe soggetto e due fidi. Per riprodurre questo caso nel prossimo corpus servono una nuova identità sintetica e acquisizioni native. Non importare l'esercizio. Gli esercizi e i profili desktop possono condividere numero pratica e NDG.

Il comando `python -m tools.copertura_pratiche` dalla radice aggiorna solo il JSON. Le impronte delle fonti sono in `fonti`. Per ogni pratica, `campi` distingue i valori pieni e vuoti del record consolidato. Le altre chiavi del vocabolario sono assenti. Nei casi mutui, `trascrizioni` distingue valori pieni, parziali e vuoti tra le sole chiavi previste nell'esercizio. La classificazione del requisito resta separata in `requisiti`.

La presenza di una chiave annotata sul desktop non misura l'accuratezza di OCR o LiLT. Per DINOv3 contano solo le immagini ammesse da `examples.jsonl` nella partizione di addestramento. Validazione, controllo e robustezza restano separati. Le corrispondenze di profilo, stato e scenario sono indipendenti. Uno zero su un asse privo di dati confrontabili non dimostra l'assenza del caso.

### Grafo e fonti dell'atlante

Il grafo parte da `qsearch`. I 74 nodi del processo sono raggiungibili tenendo conto delle alternative disponibili fra pratiche diverse. Sette nodi esterni forniscono esempi negativi. `role` separa attività operative, strumenti di supporto, fasi successive e situazioni esterne. `screen` indica una delle nove viste di acquisizione. Il valore nullo esclude lo scatto del catalogo. Il campo `scope` distingue un riscontro di pagina, un riscontro di contesto e la sola simulazione. `sources` contiene identificativi `Vnn@hh:mm:ss.mmm` o percorsi alle schermate storiche. L’orario diventa un nome di file tramite `videos`. `observations` contiene il numero del fotogramma, i secondi e il contenuto del riscontro.

Ogni arco specifica origine, destinazione, azione, condizione, effetto ed evidenza. In 230 casi `simulato` identifica un collegamento operativo proposto. Gli altri tre hanno evidenza puntuale per una sequenza documentale, due stati PEF della stessa pratica o gli esiti in Q-Task. Il gesto intermedio può comunque essere ricostruito. Gli [intervalli](../recordings-index/intervalli.csv) e i [passaggi temporali](../recordings-index/passaggi.csv) restano consultabili separatamente. Una successione di fotogrammi non basta a stabilire un rapporto di causa.

Le 32 righe `qtask` riguardano 23 pratiche riconoscibili. Alle 31 letture aggregate dell’indice OCR si aggiunge la testata di C19 in V07 a 00:49:06.000. `pef` raccoglie 35 letture (inclusa `V12`). Stati e fasi non documentati restano vuoti. Le [dodici famiglie di esempio](../../docs/processo-mutui.md) spiegano come esercitare il simulatore. Word è un caso esterno. Le nove pagine FICS derivano dai riferimenti storici 11–19.

## Rigenerazione

`python -m tools.index_mutui` rilegge grafo, catalogo, manifest desktop e indice video per aggiornare navigatore, registro, player e CSV. La guida usa i primi 48 esercizi. `python -m tools.desktop_multiapp` rigenera anche audit, proiezione del trainer, matrice e atlante. Il [contratto desktop](../desktop-multiapp/README.md) specifica l’uso delle immagini e la procedura di cattura.

## Esercizi PEF aggiuntivi

La ricerca ordinaria apre i numeri `89000001`–`89000288`. Per provare la modifica di fidi e garanzie usare `/?percorso=p4&caso=pef-053&guida=1`. F3 apre la guida del catalogo selezionato. Il percorso `mutui-…` mantiene i suoi 366 casi e il passaggio a Q-Task. Le 288 pratiche `pef-…` hanno una sessione indipendente. Parere e delibera sono simulazioni facoltative esterne al data entry. Le catture restano separate. Vedere [ADR 0075](../../docs/adr/0075-catalogo-mutui.md#adr-0078).
