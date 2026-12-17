# Atlante del processo mutui

**[Verifica interna della beta PEF](#verifica-interna-della-beta-pef)** · [24 casi a video](casi-pef-beta.csv) · [32 campi](riscontri-pef-beta.csv) · [Matrice delle verifiche](matrice-lacune.csv) · [Copertura P0 in Excel](copertura-P0.xlsx)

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

## Verifica interna della beta PEF

**17 dicembre 2026 · Nessuna nuova richiesta a Rita per avviare le prove interne.** Il perimetro va da Ricerca Pratica in Nuova PEF 3.0 a **Note da Richiesta** in PEF 2.0 per le tipologie già osservate. La [risposta del 27 novembre e i 31 allegati](../fonti/2026-11-27-referente/README.md) chiariscono già l’accesso e la scheda da usare. In Checklist si usa di solito **Avvia lavorazione**, che assegna la pratica all’operatore. **Visualizza Pratica** apre in sola lettura. Le risposte A1, A2, A4 e C11 delimitano questa fase. Gli altri applicativi, l’inoltro e la delibera restano nel registro delle fasi successive.

| Verifica | Esito documentale | Prossima prova interna |
|---|---|---|
| PEF-01 · Elenco | Confermati posizione delle colonne, due tabelle e significato dei testi a comparsa. | Riconciliare i tre esempi di V06 e controllare il testo BMB nel file esportato. |
| PEF-02 · Soggetti | Confermate righe e ruoli, compresi due cointestati distinti nella stessa pratica. | Riprodurre terza e quarta riga e distinguere le due filiali. |
| PEF-03 · Fidi e nota | Documentati i sei campi del fido, i tre testi estesi e la nota corretta. Rimane parziale la scelta fra più linee compatibili. | Invertire le garanzie e provare due fidi. Se la linea resta ambigua, richiedere verifica manuale prima di usare il dato. |

### Cosa mostrano i 24 casi

Il [confronto per caso](casi-pef-beta.csv) contiene **25 letture** con nome del file, tempo, tabella e codici a video. Comprende un momento per ciascuno dei 23 casi C01–C23 e per la sessione PEF di V12, più una rilettura di C20. Le sigle dei casi e le varianti descrivono il contesto temporale del [registro](../recordings-index/README.md) e degli [esercizi](pratiche-pef.csv). L’abbinamento non certifica l’identità bancaria della singola riga. I tempi indicano posizioni nel video, anche quando il numero di fotogrammi al secondo differisce dall’indice.

Per **21 casi su 24** coincidono Tipo, presenza di B/BM/BC, Stato e Fase dell’osservazione iniziale e dell’esercizio corrispondente. Il trattino nella colonna delle evidenze indica che nessuno dei tre codici è visibile. Possono esserci icone, altri codici o il badge 2.0. «Vuota» significa che la cella Fase è visibile e priva di testo. In V08 la stessa pratica passa dalla tabella inferiore con ATT e IST a 00:00:46.625 a quella superiore con LAV e IST a 00:16:58.312. Questa seconda lettura è un cambio di stato.

| Contesto V06 | Tempo | Tipo ed evidenza a video | Esercizio attuale | Stato e fase a video |
|---|---|---|---|---|
| C16 | 00:21:36.500 | BMB · B, con «BPI Mutui Origination Bstore» | `pef-016` · 0848 · BM | ATT · IST |
| C17 | 00:30:00.625 | BMB · B | `pef-017` · BMB · BM | ATT · IST |
| C18 | 00:38:05.125 | BMB · B | `pef-018` · BMB · BM | ABB · IST |

Per la beta usare la lettura del video. La dicitura 0848 del [catalogo multimodale](../recordings-index/catalogo-unificato.json) per il quarto caso di V06 è in conflitto con la cella Tipo. Il riscontro riguarda quella riga e lascia aperto l’eventuale uso del codice altrove. Prima di derivarne esempi rivedere anche le varianti degli esercizi. La fotografia P0 conserva i valori originali. Per un vero esempio di **BMB con BM** usare V04 a 00:00:36.500 e il passaggio sul simbolo a 00:00:56.000.

### Dove leggere i dati

Il [registro per campo](riscontri-pef-beta.csv) collega ciascuna chiave alla vista, al nodo di origine nel grafo, alle trascrizioni storiche, a un ritaglio oscurato, ai tempi e alla prova da eseguire. Il [percorso del client](../../src/edge-agent/assets/workflow.json) prevede 31 chiavi in nove viste. I passi p3 e p6–p8 sono facoltativi. La colonna `required_fields` descrive il singolo passo del client. L’obbligatorietà bancaria dei campi segue regole separate. La trentaduesima chiave è il testo esteso del tipo BMB, senza vista dedicata.

| Passo | Dove guardare | Riscontro da ripetere |
|---|---|---|
| Ricerca e p1 | V12 00:01:57.500, V02 00:00:34.250, V11 00:01:02.562 | Cercare per numero e controllare entrambe le tabelle. Mantenere sulla stessa riga identità, Tipo, Stato e Fase. Confrontare [BMB](../../docs/img/guida-pef/tooltip-tipo-bmb.png), [BMS](../../docs/img/guida-pef/tooltip-tipo-bms.png) e [BMM](../../docs/img/guida-pef/tooltip-tipo-bmm.png). |
| p2 | V04 00:00:40.125 e 00:00:47.875, V10 00:01:03.625 | Scorrere le [colonne della tabella](../../docs/img/guida-pef/colonne-estese.png) e tenere distinte Creazione e Data Ass./Del. |
| p3 | V01 00:01:36.875, V04 00:00:56.000, allegati 16, 18 e 19 | V01 mostra la cella con B e 2.0. Per il testo della [B isolata](../../docs/img/guida-pef/tooltip-evidenze-b.png) usare il ritaglio. [BM](../../docs/img/guida-pef/tooltip-evidenze-bm.png) e [BC](../../docs/img/guida-pef/tooltip-evidenze-bc.png) sono codici interi. [V](../../docs/img/guida-pef/tooltip-evidenze-v.png) ha un proprio testo. |
| p4 | V01 00:02:06.000 e V10 00:01:20.000 | Leggere [NDG, denominazione e ruolo](../../docs/img/guida-pef/elenco-soggetti-dieci-colonne.png) per riga. V01 mostra Fondo e cointestazione. In V10 seguono al richiedente un garante/datore di pegno e due righe «Cointestato». Conservare entrambe. |
| p5 | V01 00:04:12.000, V03 00:01:24.000, allegati 20–23 | Nella [tabella Fidi](../../docs/img/guida-pef/gestione-fidi-non-bstore.png) leggere numero, rapporto, descrizione, scadenza, importo e Tipo Op. sulla stessa linea. Escludere i totali. |
| p6 | [Fido M. CONSAP](../../docs/img/guida-pef/tooltip-fido-m-consap.png) | Verificare che il testo appartenga al fido puntato. Solo 15 immagini positive P0 riportano la chiave esatta, su 75 della vista. |
| p7 | [Garanzia CONSAP DR BIS](../../docs/img/guida-pef/tooltip-garanzia-consap-dr-bis.png) | Cercare «DR SOSTEGNI BIS» anche quando cambia la posizione della garanzia. |
| p8 | [Garanzia ipotecaria](../../docs/img/guida-pef/tooltip-garanzia-ipoteca.png) | Verificare il primo grado nella descrizione. Per p6–p8 i tempi di p5 documentano la tabella. I ritagli e le trascrizioni documentano i testi aperti. |
| p9 e `note_open` | V01 00:06:24.000, V07 00:07:12.000, V12 00:00:05.000 e 00:00:14.000 | Acquisire [Note da Richiesta](../../docs/img/guida-pef/note-da-richiesta.png) con la scheda attiva e il testo completo. Escludere [Note a Istruttoria](../../docs/img/guida-pef/note-a-istruttoria.png). [Ripetere la lettura](../../docs/navigazione-edge.md#se-la-nota-è-incompleta) se manca il fondo del testo. |

**L’ultimo filmato è incluso.** V12 dura 2 min 57,833 s e mostra il dettaglio PEF 2.0 sia aperto direttamente sia dentro Nuova PEF 3.0, poi l’elenco e la ricerca. A 00:01:08.812 si legge BMB · B · ABB · IST. Il [resoconto V26 del 26 novembre](../../docs/registrazione-pef-2026-11-26.md) descrive una registrazione di 19 min 40,033 s. Il clic che espande la nota a 09:58.700–10:00.667 è documentato solo da quella fonte in questo confronto.

### Controlli prima di consegnare la beta

1. **Allineare l’origine di due campi.** Per `tooltip_descrizione_bmb` le quattro trascrizioni provengono dall’elenco, mentre [grafo](grafo.json) e [definizione](../../src/extraction/field_definitions.py) rimandano a p6 e Fidi. Verificare il valore esportato anche con le nove viste complete. Per `filiale_relazione` le 60 trascrizioni provengono dal dettaglio e il client la attende in p4. Il grafo rimanda a p2 e la definizione a Risultato ricerca. Usare un esempio sintetico con valori diversi per «Filiale» e «Filiale relazione». Distinguere l’origine a video dal raggruppamento in Excel.
2. **Colmare sette lacune nelle annotazioni desktop.** P0 contiene positivi con chiave esatta per 25 campi su 32. Mancano il testo BMB e le tre chiavi di ciascuna delle righe soggetto 3 e 4. In archivio ogni chiave della terza riga compare in otto schermate e ogni chiave della quarta in sei. Preparare esempi nativi con identità sintetiche e dimensioni diverse. Le righe condividono tre ruoli LiLT. Lo zero su una chiave posizionale non misura l’accuratezza del modello.
3. **Provare le alternative.** Il [simulatore](../../bper-emulator/bper_simulator_truth.py) legge il primo fido. Verificare il riferimento di linea con due fidi, garanzie invertite, una nota troncata e una seconda lettura integra. Se due linee restano indistinguibili in un caso da consegnare, sottoporre a MOL solo quel dubbio con un esempio oscurato. Fino alla conferma evitare una scelta automatica arbitraria.

**Base della verifica.** Sulla revisione `33a7705` sono state confrontate le impronte dei 12 MP4 (7 h 27 min 59,595 s), dei 31 allegati e delle 133 schermate storiche di addestramento. Dei 4.478 intervalli indicizzati, 696 riguardano PEF. La rilettura mirata con OCR locale delle etichette ha usato 132 istanti, compresi i 68 [riscontri PEF](../recordings-index/riscontri.csv), con ulteriori ispezioni delle colonne a video. La verifica si basa sull’indice esistente e su questi campioni. Non comprende un nuovo ascolto integrale o un collaudo del software.

Escluse cinque schermate di Scheda Privati, **128 schermate di 18 pratiche** danno 952 coppie schermata–chiave per le 32 chiavi, con esito `TRASCRITTO` e valore presente. Sono conteggi di disponibilità delle fonti. Per le immagini desktop il registro riprende [P0](copertura-p0.json), con le sole annotazioni positive di addestramento ammesse e deduplicate per immagine. Le registrazioni, le immagini storiche e gli allegati restano fonti documentali, esclusi dall’addestramento dei nuovi modelli.

### Come aggiornare le verifiche aperte

La matrice CSV è un registro interno da aggiornare a mano, separato dalla fotografia tecnica P0. Mantiene tre assi.

| Asse | Che cosa conserva | Come leggere i riferimenti |
|---|---|---|
| Tipologia | 23 famiglie dei 366 esercizi mutui e 68 denominazioni dei 288 esercizi PEF. | `FAM` usa `flow.kind`, `PRO` usa `flow.productName`. Le due classificazioni si sovrappongono. La presenza di un esercizio sintetico non dimostra l’uso in banca. |
| Flusso | Le tre verifiche PEF e il percorso dall’incarico all’inoltro, con controlli, eccezioni, rientro e lacune del grafo. | Nei [12 video](../recordings-index/README.md) si distinguono 9 lavorazioni fino alla conferma Q-Task, 14 riesami e una sessione solo PEF. La conferma in Q-Task lascia da verificare lo stato finale PEF. |
| Applicativo | Le 16 superfici censite nel [catalogo](../recordings-index/catalogo-unificato.json) e 6 voci senza apertura documentata nelle registrazioni. | Una finestra visibile può essere incidentale. AS/400, FICS, Scheda Privati, Scheda Immobili, GEP e Word restano fuori dalla prima fase. |

Le colonne numeriche riguardano solo le tipologie. **Senza configurazione** confronta righe soggetto, fidi, CONSAP e numero di ipoteche. **Senza stato equivalente** confronta stato e fase PEF insieme a Q-Task. I due conteggi possono sovrapporsi. **Stato non confrontabile** segnala il dato mancante in `pef-024`. I tempi nelle righe prodotto provengono dagli [scenari PEF](pratiche-pef.csv). Indicano il contesto della sessione. Per attribuire un singolo stato usare le [letture PEF](../recordings-index/stati_pef.csv) e i [riscontri puntuali](../recordings-index/riletture.csv).

Per ogni risposta mantenere l’ID e compilare **Riscontro o decisione**, **Referente** e **Data**. Aggiornare **Stato** con `Parziale`, `Confermato`, `Corretto` o `Non applicabile`. Per una correzione conservare anche la fonte, il caso e il punto del video o la data della conferma. Aggiungere i nuovi punti con ID nuovi, senza rinumerare quelli esistenti.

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
