# 0078 — Inquadratura PEF e confronto prima della sostituzione di una testa

**Accettata per i sorgenti il 17 dicembre 2026. Collaudo della beta Windows aperto.** Integra [0001](0001-normalizzazione-inquadratura-frame.md), [0071](0071-la-testa-decide-lo-scatto.md) e [0077](0077-desktop-multiapp.md). Per le decisioni sull’Elenco si applica anche [0028](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md).

## Motivo

DINOv3 elabora la stessa immagine nello stesso modo a parità di pesi e trasformazioni. Non richiede una modalità locale o remota. Conta il fotogramma consegnato al modello. Se il client vede tutta la sessione, PEF può occuparne una frazione. Se Windows individua direttamente la finestra, la stessa pagina può occupare quasi tutto il fotogramma. In entrambi i casi la larghezza viene portata a 512 pixel. Con patch da 16 pixel ci sono 32 colonne. Una pagina larga metà monitor dispone di circa 16 colonne. Anche la quota di patch che votano per PEF può cambiare. Questa quota è una misura del classificatore e può differire dalla frazione di area occupata dalla pagina.

Nel confronto iniziale sei schermate massimizzate di Gestione fidi venivano fermate perché una tabella interna sembrava una finestra. Un confronto di colore attorno al centro del riquadro cambiava risposta al variare della posizione. Alcuni ritagli ammessi escludevano la testata della pratica.

## Decisioni di cattura

- Il bersaglio è il **contenuto visibile completo della pagina**. Il controllo esige che il ritaglio includa tutto il rettangolo del contenuto, compresa la riga del numero pratica quando presente, e rimanga nella finestra. La cornice dello stesso programma è ammessa. Questo controllo geometrico precede la verifica separata della leggibilità dei dati.
- Il client preferisce i bordi visibili comunicati da Windows tramite DWM. Usa le coordinate del desktop virtuale prima dell’intersezione con il monitor, inclusi i monitor con origine negativa. Quando DWM non risponde resta disponibile GetWindowRect, che può includere bordi invisibili. Una finestra tagliata non può autorizzare lo scatto.
- Se il rettangolo di sistema occupa tutto il monitor, il client automatico applica gli stessi controlli del monitor intero. I bordi della sessione non provano che una pagina interna sia interamente visibile. Il controllo della sporgenza fisica rispetto al monitor resta attivo. Gli operatori non devono scegliere una modalità.
- Una stima che occupa la finestra di sistema può conservarne i bordi. Quando la stima indica una finestra interna o sono visibili una barra del desktop e altre finestre, il [localizzatore](../../src/edge-agent/window_finder.py) analizza i pixel. Non usa il titolo o il nome di un browser per decidere che si tratti di PEF.
- Il localizzatore valuta la finestra estesa all’area di lavoro prima delle tabelle interne. Tiene conto di una patch di incertezza, di una barra laterale, del bordo di una barra chiara e di un dock centrale. Controlla se un divisore o angoli sfalsati indicano due finestre. Per recuperare bordi superiori discordanti una barra interna interrotta non basta.
- Il consenso allo scatto richiede sia un’intersezione su unione di almeno 0,50 sia la copertura di almeno il 75% del riquadro stimato dalla testa. La seconda misura usa la soglia già prevista per la concordanza dei bordi sottili. Resta distinto il controllo sul 100% del contenuto annotato, disponibile solo in valutazione. Una scheda visibile può precisare un dettaglio già ammesso. Il controllo di visibilità, la stabilità e il blocco al cambio di pratica restano attivi.

## Conservazione delle acquisizioni valide · 18 dicembre 2026

Per la verifica successiva a `e05acf3` si confrontano separatamente la testa distribuita prima e dopo la correzione e la candidata con e senza la lettura aggiuntiva. Sullo stesso fotogramma, perdere una pagina valida, modificarne il ritaglio o introdurre un esito rischioso blocca la modifica. Un recupero su un’altra schermata non compensa la perdita. Il [confronto temporale](../../tools/capture_preservation.py) rifiuta lotti, etichette, ingressi o pesi installati diversi. La promozione richiede anche il confronto fra le due teste e tutte le prove di rilascio.

### Recupero del bordo

Il localizzatore conserva il risultato di ogni percorso già valido. Se il pannello laterale ha il colore della barra in basso, la barra può essere invisibile su un lato. Anche il confine fra pannello e testata può essere visibile solo a basso contrasto. Quando il percorso ordinario ha già scartato la finestra per un solo lato tagliato, il localizzatore verifica la continuità del divisore dal bordo comune in alto al piede della pagina. La sensibilità maggiore riguarda solo quella colonna. Il divisore deve essere unico, lasciare un pannello largo meno di un sesto dello schermo e concordare con il riquadro della testa entro una patch. Ulteriori coperture, un pannello troppo largo o bordi discordanti impediscono il recupero.

Con il tema scuro il bordo del pannello e quello della barra comune in alto possono sembrare coperture. Il recupero richiede che il bordo superiore della pagina, l’inizio del divisore e il bordo già trovato coincidano. Il lato opposto al pannello deve essere l’unico indicato come tagliato. Si misura lo scarto del divisore rispetto alla linea più vicina sulla griglia delle patch. Il divisore deve terminare sul bordo inferiore confermato e interrompersi per i sei pixel successivi, così un’icona staccata nella barra delle applicazioni non estende la pagina.

### Esclusioni nell’Elenco

Il [controllo visivo dell’Elenco](../../src/edge-agent/list_visibility.py) opera dopo il consenso della testa e dell’inquadratura. Può solo fermare uno scatto. La dicitura isolata «Nessun risultato» può riguardare la prima o la seconda tabella. Per fermare lo scatto occorrono due righe isolate con la stessa forma e posizione orizzontale, separate verticalmente. Per il menu contestuale si cercano i due bordi con ombra, la riga evidenziata e le voci equidistanti allineate a sinistra. Sono previste la versione da sei comandi e quella da due. Il controllo si applica al solo Elenco PEF, senza OCR. Un aspetto diverso o un messaggio fuori dalla parte visibile possono sfuggire al controllo.

Nella vista iniziale si ferma anche un Elenco con denominazione abbreviata. La barra di scorrimento orizzontale deve trovarsi all’inizio e i tre puntini devono seguire una parola nella colonna del nome, con uno spazio prima del valore successivo. La casella di selezione non determina la linea di base del testo. Dopo lo scorrimento la data e il dettaglio al passaggio del mouse restano utili anche se il nome è abbreviato.

### Seconda lettura sperimentale

La [candidata separata](../../models/pef-beta/compact/screen-head-preserve.json) conserva i pesi per patch e la soglia del seme 0. Solo se la testa indica un’applicazione senza pagina e **sia la superficie stimata sia la quota di patch sono inferiori al 45%**, una regressione lineare regolarizzata valuta il vettore medio delle patch del processo. Una sola classe deve superare o raggiungere il punteggio 0,55 e coincidere con la seconda scelta univoca delle patch nella stessa applicazione. Sono ammesse soltanto le classi addestrate per questo recupero, Elenco e Gestione fidi. Il punteggio non è una probabilità. Una pagina già assegnata conserva nome, quota e riquadro. Restano attivi i controlli di visibilità, geometria e scheda. Nessun secondo passaggio del backbone.

La testa distribuita non contiene i parametri aggiuntivi. Il [protocollo e le misure](../../models/pef-beta/compact/README.md#conservazione-delle-finestre-medie-e-grandi) documentano i risultati della prova e i motivi per mantenere separata la candidata.

## Elenco e codici

Il [decoder condiviso](../../src/training/evaluation.py) confronta ogni cella con l’intestazione più vicina sopra la riga. Se lo scorrimento nasconde Denom., la combinazione ABI, Stato, Fase e Creazione identifica ancora la tabella. Una colonna assente non viene cercata nella tabella precedente. Evidenze rimane ancorata a destra.

Si controllano i codici dell’Elenco. Una descrizione nel Dettaglio può invece essere estesa. L’elenco di categorie della [guida](../guida-pef.md) non specifica una sigla verificata per ogni voce. La verifica automatica è limitata alle sigle riportate in LIST_CODES. Per Tipo sono ammessi BMB, BMS e BMM. BMI è una lettura dubbia. Per Stato sono ammessi LAV, ATT, SOS, SOSP, APP e ABB. La sigla RESP resta da confermare. Per Fase sono riconosciuti VEP, IST, PRO e DEL oltre a RIC e PAR documentati nel simulatore. Mancano ancora le sigle di Preistruttoria, Valutazione e Completamento. Una sigla sconosciuta, per esempio ATTD, resta vuota anche dopo le regole di coerenza. La Coda segnala la lettura incompleta e consente la verifica dell’operatore. Non si presume che ATTD significhi ATT.

## Riproduzione

Usare Python 3.12 dalla radice con gli asset del client. Per il solo localizzatore bastano NumPy e Pillow. La misura delle teste richiede i pesi locali DINOv3. La prova del worker richiede le dipendenze del client. I comandi scrivono i risultati fuori dagli asset.

```sh
python -m tools.capture_gate --source validation --mode locator --route monitor --out outputs/locator.json
python -m tools.capture_gate --source validation --mode heads --route monitor --out outputs/heads.json
python -m tools.capture_gate --source holdout --mode heads --out outputs/holdout.json
python -m tools.capture_gate --source fresh --fresh data/pef-beta/capture-probe --mode heads --route session --out outputs/session.json
python -m tools.capture_gate --source fresh --fresh data/pef-beta/capture-probe --mode worker --out outputs/worker.json
python -m tools.capture_gate --source fresh --fresh data/pef-beta/capture-probe --mode gate --out outputs/gate.json
python -m tools.check_pef_fields --out outputs/field-check.json
```

Per ricostruire il confronto iniziale di [screen-metrics.json](../../models/pef-beta/screen-metrics.json) usare la revisione `932ae31` con i comandi `heads` per validazione e verifica. Il confronto storico usa i token di validazione arrotondati a float16 come nel trainer, mentre il worker elabora i pixel originali. La validazione usa esclusivamente le righe `validazione`. L’archivio di controllo e la robustezza sono esclusi. La misura LiLT verifica l’impronta delle predizioni di ogni pagina rispetto al riferimento prima di confrontare le singole chiavi.

La prova `locator` ripete il riquadro ideale e lo spostamento di un bordo alla volta di una patch. Conta a parte i cambi di decisione e quelli del ritaglio. La prova `heads` applica le due teste agli stessi token. Le voci `raw`, `after` e `result` descrivono rispettivamente l’identità proposta, la decisione dopo i controlli e l’esito verificato sul contenuto. La prova `worker` usa il vero BPERCaptureWorker, il router e i modelli. Ripete ogni fotogramma con un orologio simulato fino all’accodamento, sostituendo la sorgente mss, l’API delle finestre e la coda di destinazione. Ogni prova riparte da una sessione pulita. La misura non copre il tempo reale di rete, l’OCR end-to-end o il passaggio fra pratiche.

Il comando `gate` restituisce un codice diverso da zero quando manca una prova, la candidata perde uno scatto valido, ammette una pagina errata o un negativo, produce un ritaglio incompleto oppure manca il riferimento o una finestra piccola. Anche una sostituzione a totale invariato blocca la promozione. La verifica comprende i due percorsi del lotto indipendente, le regressioni sui 111 monitor di verifica e il confronto sul monitor di validazione. Per simulare una finestra di sistema che contiene l’intera sessione a parità di pixel usare `--route session` con `--mode worker` o `--mode heads`. Non sostituisce file del client. La prova in Modal è facoltativa e usa [il lanciatore dedicato](../../tools/modal_capture_gate.py).

Il [lotto sintetico indipendente](../../data/pef-beta/capture-probe/manifest.jsonl) è riservato al test. Le 125 immagini sono renderizzate da Chromium senza ridimensionare screenshot. Per rigenerarlo in una directory nuova occorre Playwright con Chromium e la revisione del simulatore indicata in `capture.py`.

```sh
python bper-emulator/desktop/capture_probe.py --out outputs/probe --chromium /usr/bin/chromium
```

Una rigenerazione con gli stessi otto casi costituisce una ripetizione. Per valutare modifiche suggerite da questi risultati occorrono nuove pratiche indipendenti.

Per ripetere il controllo aggiuntivo della sessione a schermo intero usare i [dodici fotogrammi di quattro altre pratiche](../../data/pef-beta/session-probe/manifest.jsonl). Il comando di generazione è facoltativo. Il lotto verifica la parità fra i due ingressi e contiene solo l’Elenco visibile, coperto o fuori schermo. Da solo non è sufficiente per autorizzare una sostituzione del modello.

```sh
python bper-emulator/desktop/capture_probe.py --session-check --out outputs/session-probe
python -m tools.capture_gate --source fresh --fresh data/pef-beta/session-probe --mode worker --route monitor --out outputs/monitor-check.json
python -m tools.capture_gate --source fresh --fresh data/pef-beta/session-probe --mode worker --route session --out outputs/session-check.json
```

## Evidenze e decisione sulla beta

I risultati di questa sezione sono riferiti a `d6da08f`, con 772 monitor di validazione. Dal commit `7479575` la validazione comprende altre 60 immagini. Il [confronto sulle finestre piccole](../../models/pef-beta/compact/README.md) riporta i risultati separati per la candidata successiva.

Le [misure per immagine e gruppo](../../models/pef-beta/capture-check.json) distinguono il riferimento 1912 × 1012, dimensioni effettive, tema, tipo di barra, stato della finestra e singole eccezioni. Il [riscontro LiLT](../../models/pef-beta/field-check.json) conserva i cambi di esito per chiave senza trascrivere dati personali. I dati del test provengono dal simulatore.

### Validazione usata per lo sviluppo

Sui 772 monitor ci sono 250 pagine attese e 522 schermate da escludere. Per confrontare i dati storici si contano le pagine corrette dopo i controlli del client. L’ultima verifica esige anche che la pagina sia completa e che il ritaglio rimanga nella finestra. La differenza fra i due conteggi può dipendere anche da pixel esterni, per esempio dalla barra delle applicazioni.

| Testa | Pagina corretta prima → dopo | Ritaglio conforme prima → dopo | Errate dopo | Mancate dopo | Scatti sui negativi prima → dopo |
|---|---:|---:|---:|---:|---:|
| Distribuita | 234 → 240 | 177 → 240 | 1 | 9 | 51 → 50 |
| Candidata | 238 → 243 | 180 → 243 | 0 | 7 | 13 → 13 |

La correzione non introduce nuovi falsi scatti o perdite di ritagli validi per la stessa testa. Sostituire la distribuita con la candidata resta un’altra decisione. La candidata perde due scatti validi (desktop-003497 e desktop-003524). Su desktop-001768 cambia pagina pur restando errata. Il confronto appaiato conserva gli identificativi delle differenze.

### Verifica separata sui 111 monitor di riferimento

La misura statica usa 63 positivi e 48 negativi. Sui monitor interi la candidata recupera le sei perdite di Gestione fidi delle pratiche `probe-08` e `probe-12` e le tre dell’Elenco con pannello laterale di `probe-13`. Risultano 39/39 sul gruppo massimizzato, rispetto a 33/39 prima della correzione. La distribuita resta a 38/39.

| Ingresso | Testa | Corrette e complete | Errate | Mancate | Scatti sui negativi |
|---|---|---:|---:|---:|---:|
| Monitor | Distribuita | 57/63 | 0 | 6 | 0/48 |
| Monitor | Candidata | 63/63 | 0 | 0 | 0/48 |
| Finestra simulata | Distribuita | 61/63 | 1 | 1 | 2/48 |
| Finestra simulata | Candidata | 59/63 | 2 | 2 | 0/48 |

### Lettura delle tabelle

Su 48 pagine di validazione i campi corretti passano da 365 a 375 su 380. Sulle 62 pagine delle otto pratiche di verifica passano da 450 a 465 su 485. Quindici valori prima assenti sono corretti. Restano 14 valori errati e 6 assenti. Il numero di valori diventati errati è zero. La lettura ATTD in `test-probe-10-p2` resta fuori dall’output. Questo risultato misura il decoder con le parole OCR già disponibili, senza modifiche ai pesi di LiLT.

### Prova del localizzatore senza modello

Sui 270 monitor di validazione pertinenti, tutti i 250 contenuti completi sono ammessi e i 20 coperti o fuori monitor restano respinti, anche spostando ciascun bordo di una patch. Sulle 116 massimizzate rimangono invariati sia il ritaglio sia la decisione. Negli altri gruppi cambia il rettangolo di otto immagini respinte e di una pagina con pannello laterale. Le decisioni rimangono invariate.

Sul lotto indipendente, con il riquadro ideale, passano tutte le 61 pagine e vengono respinte tutte le 16 immagini parziali nei due percorsi. Su monitor intero lo spostamento di una patch cambia la decisione su una sovrapposizione (`verifica-pef-01-p1-overlap`). Questo caso resta aperto. La misura con il modello reale usa il riquadro effettivamente prodotto dalla testa.

### Lotto indipendente di 125 monitor

Le otto pratiche coprono 61 schermate attese e 64 negativi. I negativi comprendono Home, Ricerca, Note a Istruttoria, Word, un altro applicativo, Q-Task, sovrapposizioni e finestre oltre il bordo. Le cifre si riferiscono a soste statiche. I profili non sono bilanciati per dimensione e tema, quindi i confronti fra temi risentono delle diverse pratiche e dimensioni.

**Effetto delle modifiche al client.** Riapplicando le regole precedenti e quelle corrette alle stesse predizioni su monitor, le pagine corrette con ritaglio conforme salgono da 37 a 56 per la testa distribuita e da 23 a 45 per la candidata. Entrambe recuperano 12 ritagli non conformi. Le altre pagine recuperate provenivano da scatti mancati, sette per la distribuita e dieci per la candidata. Nessuna delle due perde uno scatto prima corretto a parità di pesi. Il confronto fra teste diverse, invece, mostra una perdita sulle finestre piccole.

| Pagine attese | Distribuita su monitor | Candidata su monitor | Distribuita su finestra | Candidata su finestra |
|---|---:|---:|---:|---:|
| Riferimento 1912 × 1012 | 9/9 | 9/9 | 9/9 | 9/9 |
| Massimizzate, riferimento incluso | 27/32 | 31/32 | 31/32 | 31/32 |
| Libere sopra il 45% | 7/7 | 7/7 | 7/7 | 7/7 |
| Libere sotto il 45% | 15/15 | 0/15 | 15/15 | 13/15 |
| Pannello laterale | 7/7 | 7/7 | 7/7 | 7/7 |
| Tema chiaro | 42/47 | 31/47 | 46/47 | 44/47 |
| Tema scuro | 14/14 | 14/14 | 14/14 | 14/14 |
| **Corrette e complete** | **56/61** | **45/61** | **60/61** | **58/61** |
| Errate | 0 | 1 | 0 | 1 |
| Mancate | 5 | 15 | 1 | 2 |
| Scatti sui negativi | 0/64 | 0/64 | 4/64 | 0/64 |

Il controllo della coda del client ha riprodotto le decisioni della prova statica in tutti i 500 confronti, con 125 fotogrammi, due teste e due ingressi. I risultati dei diversi comandi sono stati raccolti separatamente e valutati insieme con `gate_passes`.

### Monitor e sessione a parità di pixel

Su cinque schermate si è confrontato l’ingresso al router in tre condizioni. Il monitor e il rettangolo di sistema che racchiude tutta la sessione hanno restituito impronte RGB, pagina, riquadro e quota identici in tutti e cinque i casi. In `verifica-pef-05-p5` la quota della candidata è 34,4% sul desktop e 91,0% sulla sola finestra. Sul primo ingresso resta sotto il 45,34% richiesto dalla testa. Sul secondo riconosce Gestione fidi.

Il confronto esteso a 125 schermate per due teste ha restituito la stessa previsione in 250 confronti su 250. Prima di `bd19662` il localizzatore ammetteva tuttavia due pagine tagliate quando riceveva anche il rettangolo della sessione. La riproduzione nel worker con la candidata conferma i due scatti indebiti su `verifica-pef-01-p1-outside` e `verifica-pef-02-p1-outside`. Dopo la correzione entrambi vengono fermati. La prova statica ripetuta mostra la stessa decisione finale e lo stesso ritaglio sui 250 confronti.

I 125 fotogrammi restano indipendenti per il confronto dei pesi. Poiché due di essi hanno rivelato il difetto della sessione, per confermare questa correzione sono state create altre quattro pratiche. Nel worker, per ciascuna testa e ciascun ingresso, le quattro pagine complete sono state accodate e tutte le otto pagine coperte o fuori monitor respinte. I 12 esiti coincidono caso per caso. Questo è un confronto controllato su Linux. Compressione di rete, DPI, barre effettive della sessione e geometria Windows dal vivo restano da verificare.

**Decisione.** Mantenere i pesi esistenti. La candidata perde le 15 finestre piccole su monitor intero e scambia Soggetti per Note su `verifica-pef-08-p4`. La distribuita su finestra simulata ammette una schermata Q-Task e tre finestre coperte. Anche con il miglioramento geometrico la beta Windows resta bloccata. Per la prossima iterazione introdurre nel solo addestramento altre pratiche native con finestre piccole, Soggetti e Note, Q-Task e coperture. Usare nuove identità per la verifica indipendente. Prima del pacchetto ripetere sul desktop remoto di MOL con PEF massimizzata e poi libera, verificando a ogni passaggio il contenuto che entra in coda.
