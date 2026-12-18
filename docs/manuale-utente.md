# Manuale utente: BPER Data Extractor & Edge Agent

Guida operativa all'uso quotidiano del **BPER Edge Agent** (cattura dello schermo dal vivo, interamente offline), con un'appendice tecnica dedicata al supporto IT e agli strumenti per analisti e sviluppatori (**GUI desktop Tkinter** e **CLI batch**).

> **Nota sulla riservatezza:** tutti gli screenshot e gli esempi di questo manuale utilizzano esclusivamente dati sintetici (generati dall'emulatore interno) oppure ritagli con dati sensibili oscurati. Nessun dato reale di clienti o pratiche bancarie è riprodotto in questa guida.

---

## Indice

### Parte I: guida per l'operatore (BPER Edge Agent)
1. [Panoramica: a chi è rivolto ogni strumento](#1-panoramica-a-chi-è-rivolto-ogni-strumento)
2. [Quickstart in 2 minuti](#2-quickstart-in-2-minuti)
   - [2.1 Buone pratiche per la cattura in PEF](#21-buone-pratiche-per-la-cattura-in-pef)
3. [Avvio quotidiano e chiusura sicura](#3-avvio-quotidiano-e-chiusura-sicura)
   - [3.1 Avviare l'Edge Agent](#31-avviare-ledge-agent)
   - [3.2 Ridurre a icona o chiudere l'applicazione](#32-ridurre-a-icona-o-chiudere-lapplicazione)
4. [Guida all'interfaccia BPER Edge Agent](#4-guida-allinterfaccia-bper-edge-agent)
   - [4.1 Barra di stato, navigazione e scorciatoie da tastiera](#41-barra-di-stato-navigazione-laterale-e-scorciatoie-da-tastiera)
   - [4.2 Scheda «Cattura» e «Guida alla pratica»](#42-scheda-cattura-e-guida-alla-pratica)
   - [4.3 Scheda «Dati estratti»: ricerca, correzioni e bozze](#43-scheda-dati-estratti-ricerca-correzioni-e-bozze)
   - [4.4 Esportare una pratica: versioni, pratica non completa e storico](#44-esportare-una-pratica-versioni-pratica-non-completa-e-storico)
   - [4.5 Scheda «Coda»: stato letture e gestione conflitti](#45-scheda-coda-stato-letture-e-gestione-conflitti)
     - [Doppia lettura della nota](#doppia-lettura-della-nota)
   - [4.6 Scheda «Mappa»: diagramma del processo e cronologia](#46-scheda-mappa-diagramma-del-processo-e-cronologia)
   - [4.7 Blocco di sicurezza «Cattura in pausa»](#47-blocco-di-sicurezza-cattura-in-pausa)
   - [4.8 System tray di Windows, notifiche e tema scuro](#48-system-tray-di-windows-notifiche-e-tema-scuro)
5. [Tutorial passo-passo: acquisire una pratica BPER dall'inizio all'Excel](#5-tutorial-passo-passo-acquisire-una-pratica-bper-dallinizio-allexcel)
   - [Due fidi nella stessa pratica](#due-fidi-nella-stessa-pratica)
   - [Numero illeggibile o garanzia da verificare](#numero-illeggibile-o-garanzia-da-verificare)
6. [Esempi pratici e domande frequenti dell'operatore (FAQ)](#6-esempi-pratici-e-domande-frequenti-delloperatore-faq)
   - [6.1 Cinque situazioni tipiche di lavoro](#61-cinque-situazioni-tipiche-di-lavoro)
   - [6.2 Risoluzione dei problemi frequenti per l'operatore](#62-risoluzione-dei-problemi-frequenti-per-loperatore)

### Parte II: appendice per supporto IT, analisti e sviluppatori
7. [Predisposizione postazione, `config.ini`, `.env` offline e recupero IT](#7-predisposizione-postazione-configini-env-offline-e-recupero-it)
8. [Uso della GUI desktop Tkinter (`gui_app.py`): estrazione da file](#8-uso-della-gui-desktop-tkinter-gui_apppy-estrazione-da-file)
9. [Uso da riga di comando (CLI batch `main.py`) ed esempi PowerShell](#9-uso-da-riga-di-comando-cli-batch-mainpy-ed-esempi-powershell)
10. [Riferimento rapido dei 45 campi estratti](#10-riferimento-rapido-dei-45-campi-estratti)

---

## Parte I: guida per l'operatore (BPER Edge Agent)

## 1. Panoramica: a chi è rivolto ogni strumento

Il sistema estrae automaticamente fino a 45 campi strutturati dalle schermate dell'applicativo creditizio BPER (**Nuova PEF 3.0**, **PEF 2.0** e **Scheda Privati**) attraverso tre interfacce distinte per ruolo:

| Strumento | Destinatario e utilizzo | Rete / API Key | Input | Output principale |
|---|---|---|---|---|
| **BPER Edge Agent** (`EdgeAgent.exe`) | **Operatore del data entry** nel lavoro quotidiano davanti al browser o al desktop remoto (VDI) BPER. Riconosce da solo le pagine a video, guida sulle viste mancanti e consolida ogni pratica in una riga, anche se la lavori in più sessioni. Registra chi lavora e ogni versione esportata. Non richiede configurazione di file. | Solo offline (modelli locali su CPU, nessuna API key) | Cattura live del monitor | Un file Excel versionato per pratica (`pratica-N_vK.xlsx`) + archivio locale cifrato con lo storico |
| **GUI desktop Tkinter** (`python gui_app.py`) | **Analisti e sviluppatori** per prove su screenshot già salvati come file immagine, con confronto opzionale rispetto a un CSV di verifica. | Richiede rete + `LLM_API_KEY` (OpenAI o Google Gemini) | File `.png`, `.jpg`, `.jpeg` (+ `dati.csv` opzionale) | Albero interattivo a video, `poc_results_gui.csv`, `poc_outputs_gui.json` |
| **CLI batch** (`python main.py`) | **Analisti e sviluppatori** per valutare intere cartelle, misurare l'accuratezza (`RAW` / `FILTERED`) e controllare token e costi per schermata. | Richiede rete + `LLM_API_KEY` (OpenAI o Google Gemini) | Cartella `INPUT_DIR` + verità (`dati.csv` o `valori.csv`) | Report in console, `poc_outputs_improved.json`, `poc_debug_improved.csv` |

---

## 2. Quickstart in 2 minuti

Per acquisire le pratiche dal vivo mentre lavori in BPER PEF bastano cinque passaggi:

1. **Apri l'Edge Agent e scrivi il tuo nome:** fai doppio clic sull'icona **Edge Agent** predisposta sulla postazione (oppure su `EdgeAgent.exe` nella cartella dell'applicazione). Nella finestra **EdgeAgent · Operatore** scrivi nome e cognome e premi **Inizia**.
2. **Avvia la cattura:** clicca sul pulsante **Avvia** in alto a destra (oppure premi il tasto `F9`). Un bordo rosso sottile incornicia il monitor osservato per confermare che l'acquisizione è attiva.
3. **Apri PEF sul monitor con il bordo rosso.** Per iniziare, massimizza il browser o la VDI e imposta lo zoom del browser al **100%**. Cerca la pratica in **Nuova PEF 3.0**. Da **Elenco Pratiche** in poi, lascia ferma ogni vista utile per circa 2 secondi. Segui la **Guida alla pratica** e [controlla quando puoi passare alla vista successiva](#21-buone-pratiche-per-la-cattura-in-pef).
4. **Controlla la riga in Dati estratti.** Confronta **Numero pratica** e **NDG** con la testata PEF. Se vedi [due fidi nella stessa pratica](#due-fidi-nella-stessa-pratica), verifica insieme numero del fido, rapporto, importo e garanzie. Confronta la nota con l'originale. Se **Coda** segnala **Nota · verifica cifre e segni**, [riacquisisci la nota](#doppia-lettura-della-nota).
5. **Esporta la pratica.** Controlla il numero sul pulsante **Esporta pratica N** prima di premerlo. Scegli la cartella aziendale. L'agent salva `pratica-N_v1.xlsx`, poi `_v2`, `_v3` a ogni nuova esportazione. Se manca qualcosa, la pratica resta in lavorazione.

> **Hai aperto la pratica sbagliata?** Prima di proseguire, riapri il dettaglio corretto e confronta il numero in testata con la **Guida alla pratica**. Se vedi **Cattura in pausa**, premi prima **Verifica e riprendi**. Poi controlla **Coda → Mostra solo da verificare**. Trovi i passaggi nella [sezione 4.7](#47-blocco-di-sicurezza-cattura-in-pausa).

![Finestra iniziale di BPER Edge Agent pronta all'avvio](img/manuale-utente/01-cattura-avvio.png)

*La scheda **Cattura** all'apertura: barra di stato in alto con il pulsante **Avvia** (`F9`), selettore della sessione, riepilogo e registro attività.*

### 2.1 Buone pratiche per la cattura in PEF

**Per iniziare, ti consigliamo di massimizzare la finestra di PEF e usare lo zoom del browser al 100%.** Puoi anche lavorare con una finestra più piccola o adattare lo zoom per leggere meglio. Tieni la finestra interamente visibile su un solo monitor. Una volta trovata una disposizione comoda, mantienila durante la pratica.

| Sulla tua postazione | Come disporre le finestre |
|---|---|
| Un monitor | Dopo **Avvia**, usa **Riduci in tray** per lasciare PEF in primo piano. La cattura continua. Puoi riaprire l'agent dall'icona accanto all'orologio per controllare la **Coda**. |
| Due monitor | Tieni PEF sul monitor con il bordo rosso e la **Guida alla pratica** sull'altro. Evita di dividere la finestra PEF tra i due schermi. |
| Desktop remoto (VDI) | Se puoi, apri la sessione a schermo intero e massimizza PEF al suo interno. Controlla che la barra della sessione lasci visibili la testata e il numero pratica. Dopo una riconnessione verifica di nuovo il monitor e la pratica. |
| Monitor molto largo o 4K | Se la lettura è imprecisa, prova a restringere la finestra mantenendo leggibili la testata e i dati. Se invece manca l'ultima riga della nota, espandi la nota e allarga la finestra prima di ridurre lo zoom. |

**Quando puoi cambiare vista?** Attendi che la pagina finisca di caricarsi. Sposta il puntatore fuori dai dati. Se devi acquisire un tooltip, lascia invece il puntatore sulla cella e il fumetto aperto fino allo scatto.

| Nella Guida alla pratica vedi | Cosa fare |
|---|---|
| **Vista rilevata** | La pagina è stata riconosciuta. Lascia ferma la vista senza scorrere o cambiare scheda. |
| **In coda** | L'agent ha scattato l'immagine. Puoi passare alla vista successiva della stessa pratica mentre l'agent legge i dati. |
| **Acquisita** | La guida ha registrato la vista. Prima dell'export confronta i valori in **Dati estratti** con PEF. |
| **Visibile in parte** | Sposta le finestre che coprono PEF, attendi che spariscano le notifiche e controlla che tutti i bordi siano dentro il monitor. Se lo scatto manca ancora, segui la [procedura di recupero](#3-la-pagina-bper-è-ferma-ma-lacquisizione-automatica-non-scatta). |
| **Da riprovare** o **Da riacquisire** | Apri **Coda**, seleziona la lettura e segui l'indicazione sotto la tabella. Verifica il numero pratica prima di ripetere lo scatto. |

**Esempio.** Dopo **Gestione Fidi e Garanzie**, apri **Note da Richiesta**. La scheda centrale **Note a Istruttoria** è fuori dal percorso di cattura. Espandi **Nota della richiesta** e verifica che il numero pratica e l'ultima riga siano visibili insieme. Prima di esportare, confronta il testo con l'originale, soprattutto importi, percentuali e segni.

---

## 3. Avvio quotidiano e chiusura sicura

### 3.1 Avviare l'Edge Agent

L'applicazione viene consegnata già pronta all'uso sulla postazione Windows: funziona senza connessione a Internet e non richiede chiavi né modifiche a file di configurazione.

1. Fai doppio clic sul collegamento **Edge Agent** (o su `EdgeAgent.exe`). All'apertura il programma verifica automaticamente l'integrità dei modelli locali.
2. **Scrivi chi sta lavorando:** compare la finestra **EdgeAgent · Operatore** con la domanda *Chi sta lavorando su questa postazione?*. Scrivi nome e cognome e premi **Inizia**. Il campo è sempre vuoto, anche se ieri hai usato la stessa postazione, e serve almeno una lettera (al massimo 80 caratteri). **Esci** chiude il programma senza aprire l'archivio. La finestra compare anche quando l'agent parte da solo all'accesso di Windows.
3. **Protezione istanza singola:** se l'Edge Agent era già aperto e nascosto nell'area di notifica di Windows (accanto all'orologio), un nuovo doppio clic non avvia una seconda copia: riporta in primo piano la finestra esistente e chiede di nuovo il nome di chi lavora. Se annulli, l'operatore resta *non registrato* e la cattura si ferma finché non indichi un nome.

![Finestra EdgeAgent · Operatore all'avvio](img/manuale-utente/11-operatore.png)

*La finestra **EdgeAgent · Operatore**: il nome che scrivi firma le acquisizioni, le correzioni e le versioni esportate.*

> **Perché il nome:** la postazione può essere usata da più persone nello stesso giorno. Il nome firma ogni acquisizione, correzione, decisione ed export nello storico della pratica. L'agent registra anche l'utente Windows della sessione, visibile solo nello **Storico versioni**. Nel registro tecnico (`edge-agent.log`) compaiono operatore, pratica e versioni, mai i valori dei campi, i motivi o gli NDG.

### 3.2 Ridurre a icona o chiudere l'applicazione

- **Continuare in background (`X` o `Riduci in tray`):** cliccare sulla `X` della finestra o sul pulsante **Riduci in tray** nasconde la finestra nell'area di notifica di Windows mantenendo attiva la cattura dello schermo.
- **Chiudere completamente il programma (`Ctrl+Q` oppure `Esci` dal menu dell'icona nella tray):**
  - se è in corso il salvataggio di una modifica o un'esportazione Excel, la finestra attende automaticamente il completamento della scrittura prima di chiudersi;
  - se ci sono pratiche senza una versione aggiornata (elencate come `Pratica N`), righe senza numero PEF non esportate o schermate ancora in elaborazione, compare l'avviso **`Dati non esportati`** con due scelte: **`Torna all'app`** (per esportare subito) oppure **`Esci e conserva le sessioni`** (i dati restano salvati e cifrati sul PC; le pratiche a metà si riprendono all'apertura successiva).

---

## 4. Guida all'interfaccia BPER Edge Agent

### 4.1 Barra di stato, navigazione e scorciatoie da tastiera

La finestra dell'Edge Agent è divisa in due aree fisse sempre accessibili:

- Le **schede in alto** permettono di passare in ogni momento tra **Cattura**, **Dati estratti**, **Coda** e **Mappa** senza interrompere l'acquisizione in corso.
- **Barra di stato superiore:** mostra sempre:
  - lo stato attuale (`○ Cattura ferma`, `● Cattura in corso`, `Arresto in corso`);
  - i contatori della sessione attiva (`Sessione 1 · 15:19 · 3 elaborati su 3 · 3 pratiche`);
  - chi sta lavorando (`Operatore: Mario Rossi`, oppure `Operatore: non registrato`) con il pulsante **Cambia operatore**, da usare al cambio turno: da quel momento acquisizioni, correzioni ed export sono firmati dal nuovo nome;
  - il pulsante **Riduci in tray** per liberare spazio sullo schermo lasciando attivo il lavoro in background;
  - il pulsante principale **Avvia** / **Riprendi** / **Ferma**.

#### Scorciatoie da tastiera

| Tasto | Dove funziona | Azione |
|---|---|---|
| `F9` | Ovunque nella finestra dell'agent | **Avvia**, **Riprendi** o **Ferma** la cattura dello schermo |
| `Ctrl+E` | Schede *Cattura* e *Dati estratti* | **Esporta pratica N** per la pratica selezionata (in *Cattura*, l'ultima pratica della sessione); **Esporta Excel** per le righe senza numero PEF |
| `Ctrl+F` | Scheda *Dati estratti* | Porta il cursore nella casella di ricerca rapida |
| Doppio clic o `F2` | Cella in *Dati estratti* | Apre la modifica manuale della cella con salvataggio bozza |
| `Invio` o `Tab` | Cella in modifica | Conferma la correzione manuale |
| `Esc` | Cella in modifica | Annulla la modifica e scarta la bozza corrente |
| `Ctrl+Q` | Ovunque nella finestra dell'agent | Esce completamente dall'applicazione (chiedendo conferma se ci sono dati non esportati) |

---

### 4.2 Scheda «Cattura» e «Guida alla pratica»

La scheda **Cattura** governa l'acquisizione dal monitor e ti accompagna schermata per schermata.

![Scheda Cattura durante l'acquisizione con Guida alla pratica attiva](img/manuale-utente/02-cattura-attiva-guida.png)

*Durante la cattura, la **Guida alla pratica** indica il prossimo passo. Il **Riepilogo sessione** mostra quante schermate hai acquisito, quante sono in elaborazione e quante pratiche hai raccolto.*

#### Scelta della sessione e dell’operatore
- **Sessione di cattura:** all'apertura è proposta **Nuova sessione**; per continuare una sessione precedente recuperata dal disco selezionala nell'elenco (il pulsante in alto diventa **Riprendi**). Una pratica si può riprendere anche da una sessione nuova: i dati delle sessioni si uniscono per numero pratica.
- **Nome dell'operatore a ogni cattura:** la prima cattura dopo l'apertura usa il nome appena scritto. Ogni avvio successivo chiede di nuovo il nome; senza nome la cattura non parte.
- **Operatore non indicato:** se l'agent viene lanciato di nuovo mentre è aperto e alla domanda sul nome rispondi **Annulla**, l'intestazione mostra «Operatore: non indicato» e le pagine sono disattivate. Premi **Cambia operatore** e scrivi nome e cognome per riprendere: fino ad allora non si cattura, non si corregge, non si decide e non si esporta.

> **Finestre molto larghe.** Se la lettura è imprecisa, prova prima lo zoom del browser al 100%. Se serve, restringi la finestra tenendo visibili la testata e le colonne che stai leggendo. Per le note controlla anche l'ultima riga.
>
> **Riavvio automatico.** Se il servizio interno di cattura si interrompe in modo imprevisto, l'agent tenta fino a 3 riavvii automatici (dopo 2, 5 e 10 secondi) e mostra un avviso nell'area di notifica.

#### Come funziona la «Guida alla pratica»
Appena la cattura parte, compare il riquadro **Guida alla pratica**, che si aggiorna in tempo reale:
1. **Riga di stato in alto:** indica il numero pratica PEF rilevato nella testata (es. `Pratica 99000001`), l'NDG (`NDG 90000001`), il nome della vista riconosciuta sul monitor (`Gestione Fidi e Garanzie`) e l'esito (`riconoscimento in corso`, `vista rilevata`, `visibile in parte`, `in coda`, `acquisita`, `da riprovare`, `da riacquisire`).
2. **Prossima vista consigliata:** suggerisce il passo più vicino da compiere nell'applicativo BPER (ad esempio aprire un tooltip nella stessa pagina prima di cambiare scheda nel Navigatore).
3. **Menu delle viste del fascicolo e pulsante azione:** mostra quante viste obbligatorie sono già state acquisite e quante ne mancano (`4 acquisite · 1 da acquisire`). Selezionando una voce dal menu a tendina puoi usare il pulsante a destra:
   - **`Non applicabile`** *(sui 4 tooltip facoltativi)*: indica all'agent che in questa pratica quella descrizione non è troncata o non presenta tooltip, così la guida passa oltre senza chiedertelo di nuovo per quel fascicolo.
   - **`Ripristina`**: rimette tra le viste disponibili un tooltip precedentemente segnato come *Non applicabile*.
   - **`Da riacquisire`** *(su una vista già acquisita)*: riapre quella vista nella checklist del fascicolo se ti accorgi di averla catturata mentre la pagina non era nella posizione desiderata.
4. **Pratica in più sessioni:** sotto la riga di stato la guida ricorda dove altro compare la pratica (`Pratica 99000001 presente anche in Sessione 2 · 10/12 09:14`) e cosa manca ancora per l'export completo (`Per l'export completo mancano: Note da Richiesta`), contando le viste acquisite in tutte le sessioni.

#### Come distinguere un cambio di pagina da un cambio di pratica

**Il numero pratica identifica il fascicolo. L'NDG identifica il cliente.** Un cliente può avere più fascicoli. Se cambi scheda per errore, l'agent vede la schermata che hai aperto e può riconoscere una seconda pratica anche senza mostrarti un avviso.

| Cosa fai in PEF | Cosa controllare |
|---|---|
| Scorri una tabella o apri un tooltip. | Attendi che la vista sia in coda. Durante il riconoscimento, **ultimo NDG** si riferisce alla lettura precedente. |
| Passi da **Soggetti** a **Fidi**. | Se la testata conferma lo stesso numero, i dati aggiornano la stessa pratica. Una vista **rilevata** deve ancora essere letta. |
| Torni in **Elenco Pratiche**. | Puoi scorrere più risultati. Apri il dettaglio della riga voluta e verifica il numero nella testata. |
| Apri un dettaglio con un altro numero. | Controlla quale pratica compare nella guida. Ogni numero ha la sua riga e le sue viste mancanti, anche a parità di NDG. |

#### Acquisizione manuale (`Acquisisci ora`)
L'acquisizione automatica scatta dopo 2 secondi di immagine stabile. Se una pagina contiene animazioni continue, oppure se lavori su una finestra VDI con proporzioni insolite in cui una variante di tooltip non scatta da sola:
1. Seleziona il nome della pagina nel menu **Acquisizione manuale** (es. `Note da Richiesta`).
2. Clicca **Acquisisci ora**.
3. Se l'Edge Agent si trova sullo stesso monitor di BPER, la finestra dell'agent si riduce automaticamente a icona e attende 3 secondi: porta subito in primo piano la finestra BPER intera e attendi lo scatto. Quando riapri l'agent trovi la conferma sotto il pulsante.

#### Registro attività
Il pannello pieghevole in basso mostra sulla riga chiusa l’ultimo aggiornamento utile e l'eventuale conteggio degli errori distinti. Clicca su **Registro attività** per espandere le ultime 1.000 righe tecniche con orario.

---

### 4.3 Scheda «Dati estratti»: ricerca, correzioni e bozze

La scheda **Dati estratti** presenta i valori raccolti come un foglio elettronico pronto per la revisione.

![Scheda Dati estratti con colonne bloccate e cella corretta manualmente](img/manuale-utente/03-dati-estratti.png)

*La scheda **Dati estratti**: tre colonne bloccate a sinistra (`NDG`, `DENOMINAZIONE`, `Numero pratica`), fasce colorate per pagina di origine e cella corretta evidenziata con l'icona della matita.*

#### Una riga = una pratica consolidata
L'Edge Agent raccoglie le viste in una riga identificata dal numero pratica PEF. Per gli archivi storici usa l'NDG. In generale, nella stessa sessione privilegia la lettura valida più affidabile di ciascun campo. Tra sessioni diverse privilegia il valore più recente.

**I dati di un fido restano insieme.** Se due letture indicano numeri di fido o rapporti diversi, l'agent le tiene separate. Dopo una nuova acquisizione ricontrolla quale linea compare in **Dati estratti**. Una correzione manuale già confermata rimane valida anche quando ripeti lo scatto.

Se stai guardando una sessione diversa da quella in cui la cattura sta scrivendo, sopra la tabella compare l'avviso *Stai consultando la Sessione 1. La cattura in corso scrive nella Sessione 3.* con il pulsante **Mostra la sessione di cattura**.

#### Strumenti di consultazione rapida
- **Colonne bloccate a sinistra:** scorrendo verso destra lungo i 45 campi, `NDG`, `DENOMINAZIONE` e `Numero pratica` restano sempre fissi e visibili.
- **Selettore `Sessione`:** passa tra la sessione attiva e le sessioni precedenti salvate sul PC.
- **Casella di ricerca (`Ctrl+F`):** filtra all'istante le righe digitando parte del numero pratica, dell'NDG o del nome del cliente.
- Seleziona una riga e apri **Vai al campo**. Scegli la pagina di origine e poi il campo da controllare. La tabella mantiene selezionata la stessa pratica. Se la ricerca non restituisce righe, premi **Azzera filtro**.
- **Rinomina colonne:** fai doppio clic sull'intestazione di una colonna per personalizzarne l'etichetta (usata anche nell'export Excel). Lascia il testo vuoto e conferma per ripristinare il nome predefinito.

#### Correggere una cella e gestire le bozze salvate
Tutte le celle dei dati (eccetto gli identificativi strutturali `NDG` e `Numero pratica`) possono essere modificate dall'operatore:

1. Fai doppio clic sulla cella (oppure premi `F2` o inizia a digitare).
2. Mentre digiti, ogni modifica viene salvata come bozza cifrata su disco (`Salvataggio…` → `Bozza salvata.`). Se cambi scheda o l'app si chiude prima che tu prema Invio, non perdi ciò che stavi scrivendo.
3. Premi `Invio` o `Tab` per confermare il valore (oppure `Esc` per scartarlo).
4. Una cella confermata a mano mostra uno sfondo ambrato chiaro, l'icona della matita e un tooltip `Valore originale: ...`. Nessuna cattura automatica successiva può sovrascrivere una tua correzione manuale. La correzione vale per la pratica in tutte le sessioni e resta nello storico con il valore prima e dopo, la data e il tuo nome.
5. Per ripristinare il valore estratto automaticamente, fai clic con il tasto destro sulla cella corretta e scegli **`Ripristina originale`**.
6. Le righe di una sessione esclusa dalla pratica (vedi [4.4](#44-esportare-una-pratica-versioni-pratica-non-completa-e-storico)) restano visibili ma non sono modificabili: il tooltip indica il motivo dell'esclusione.

> **Letture diverse dalla tua correzione:** se dopo una correzione una nuova cattura legge un valore diverso per lo stesso campo, la tua correzione resta valida, ma il riepilogo dell'export segnala *letture diverse dalle correzioni* con il nome del campo. Controlla il valore in banca prima di esportare.

![Barra di recupero di una bozza aperta in Dati estratti](img/manuale-utente/04-dati-estratti-bozza.png)

*Se lasci una modifica a metà senza premere Invio, compare la barra della bozza: clicca **Riprendi modifica** per tornare direttamente sulla cella e confermarla, oppure **Scarta bozza**.*

---

### 4.4 Esportare una pratica: versioni, pratica non completa e storico

Ogni pratica PEF esce in **un solo file Excel**, con i dati di tutte le sessioni che l'hanno letta. Seleziona una riga della pratica in **Dati estratti** (oppure lavora la pratica in **Cattura**): il pulsante diventa **Esporta pratica N** e accanto compare il riepilogo, per esempio:

- `Pratica 99000001 · pronta per la v1`
- `Pratica 99000001 · ultima versione v2 (11/12/2026 16:02 (UTC+01:00)) · modificata dopo l'export · pronta per la v3`
- `Pratica 99000001 · manca 1 vista obbligatoria · presente anche in Sessione 2 · 10/12 09:14`

#### Si esporta solo una pratica completa

Una pratica è completa quando:
- le 5 viste obbligatorie sono acquisite, in qualunque sessione, oppure dichiarate non disponibili;
- tutte le letture della pratica sono concluse e le verifiche in **Coda** sono risolte. Se [le cifre della nota discordano](#doppia-lettura-della-nota), riacquisisci la nota nella stessa sessione.
- non ci sono modifiche di cella non confermate (bozze);
- tutte le sessioni che la contengono leggono lo stesso NDG;
- l'archivio di recupero sul PC è scrivibile.

Premi **Esporta pratica N**, scegli la cartella aziendale e l'agent salva `pratica-N_vK.xlsx`, dove `K` è il numero di versione. Non sostituisce mai un file esistente: se nella cartella c'è già un file con quel nome, scegli un'altra cartella. Un numero di versione non viene mai riusato.

**Non esiste un export parziale.** Se la pratica non è completa, la finestra **Pratica non completa** elenca cosa manca e non salva nulla. Da lì puoi chiudere i blocchi che dipendono da te, sempre indicando un motivo:
- **`Vista non disponibile: <vista>…`**: la banca non mostra quella vista per questa pratica. La vista non conta più come mancante e la decisione resta nello storico con il motivo.
- **`Escludi Sessione N…`**: compare quando due sessioni leggono NDG diversi per la stessa pratica. Escludi la sessione che appartiene a un'altra pratica: i suoi dati smettono di contare per questa pratica.
- **`Chiudi`**: torni ai dati. La pratica resta in lavorazione nell'archivio cifrato e la riprendi quando vuoi, anche in un'altra sessione o un altro giorno.

![Finestra Pratica non completa con le azioni disponibili](img/manuale-utente/12-pratica-non-completa.png)

*La finestra **Pratica non completa**: elenca i blocchi e offre solo le azioni che li chiudono.*

#### Riesportare dopo una correzione

Una pratica completa si può correggere e riesportare quante volte serve: ogni export è una nuova versione (`_v2`, `_v3`…). Se il contenuto è identico a una versione già scritta, il messaggio finale lo dice (*Il contenuto è identico alla versione 1*). Se dopo l'export arrivano nuove letture in sospeso o una vista da riacquisire, la pratica torna in lavorazione finché non sono chiuse.

#### Cosa contiene il file

- Il foglio **Dati Estratti**: una riga con le 45 colonne, la doppia intestazione colorata e il numero pratica come commento sulla cella `NDG`.
- Il foglio **Versioni**: le versioni fino a quella del file, i campi cambiati rispetto alla versione precedente (valore prima e dopo), le acquisizioni incluse, le viste dichiarate non disponibili, le letture accettate incomplete o escluse in Coda (con motivo e operatore) e le sessioni. Non elenca le correzioni intermedie.
- Le proprietà del documento: identificativo `pef:N:vK`, operatore come ultimo autore, identificativo univoco dell'export.

#### Storico versioni

Con una riga di pratica selezionata, **Storico versioni** apre in sola lettura la storia della pratica, in cinque schede:
- **Export**: ogni versione con data, operatore, file, esito (`scritta`, `non riuscita`, `esito non registrato`) e impronta SHA-256 del file;
- **Acquisizioni**: le letture numerate `g1, g2…` con sessione, vista, ora, operatore e le versioni che le includono;
- **Correzioni**: valore prima e dopo, data e operatore;
- **Decisioni ed esclusioni**: viste dichiarate non disponibili, sessioni escluse e riammesse, ripristini e copie non registrate, con il motivo;
- **Sessioni**: le sessioni che contengono la pratica, con operatore e utente Windows.

![Storico versioni di una pratica](img/manuale-utente/13-storico-versioni.png)

*La finestra **Storico versioni · Pratica 99000001**: le schede si consultano e non si modificano.*

#### Righe senza numero PEF

Le righe senza numero PEF (archivi storici) si esportano per sessione con **Esporta Excel**. Con letture in sospeso o da verificare l'export non parte: la finestra offre solo **Attendi** o **Torna ai dati**.

#### Se l'archivio sul PC non è scrivibile

Con il disco pieno o la replica inaccessibile la cattura si ferma e la versione non può essere registrata. Se la pratica è altrimenti completa, la finestra **Pratica non completa** offre **`Salva copia non registrata…`**: salva `pratica-N_non-registrata_<data>.xlsx`, marcato NON REGISTRATA, senza numero di versione. Quando il disco torna disponibile, alla riapertura dell'agent la copia entra nello storico della pratica.

---

### 4.5 Scheda «Coda»: stato letture e gestione conflitti

La scheda **Coda** mostra in tempo reale lo stato di lavorazione di ogni singolo screenshot acquisito in tutte le sessioni.

![Scheda Coda di elaborazione con filtro verifiche e guida sui conflitti](img/manuale-utente/05-coda-elaborazione.png)

*Seleziona la lettura in **Coda**. In basso trovi l'istruzione per quello stato e le eventuali azioni disponibili.*

- **Riepilogo in alto.** Indica quante schermate sono `In lettura`, `In coda` o `In attesa delle precedenti`. Ogni scatto conserva il contesto in cui è stato acquisito. Se intanto apri un'altra pratica, controlla la colonna **Pratica** della lettura appena conclusa.
- **Filtro `Mostra solo da verificare (N)`:** spuntalo prima di esportare per isolare subito eventuali catture rimaste in sospeso o in conflitto. Una lettura da verificare blocca l'export della sua pratica finché non è risolta.

#### Cosa significano gli stati in Coda e cosa fare

| Stato mostrato in Coda | Significato | Azione richiesta all'operatore |
|---|---|---|
| `In coda` / `In lettura` / `Salvataggio` | Lo screenshot è stato salvato ed è in fase di elaborazione locale su CPU. | Nessuna: puoi già passare alla schermata successiva in BPER. |
| `Secondo tentativo` | Una lettura lenta o interrotta viene automaticamente ripetuta una volta. | Attendi il completamento automatico. |
| `In attesa delle precedenti` | La schermata è già stata letta, ma attende che termini uno scatto precedente della stessa sessione. | Attendi il completamento dello scatto precedente. |
| `Elaborata` | I campi estratti sono stati consolidati nella riga della pratica in *Dati estratti*. | Nessuna. |
| `Ignorata · schermata non BPER` / `Navigazione` | Pagina di cortesia o ricerca senza una pratica aperta. | Nessuna (non entra nell'Excel). |
| `Nota · verifica cifre e segni` | Le due letture della nota discordano. L'export della pratica è bloccato. | [Riacquisisci la nota](#doppia-lettura-della-nota) nella stessa sessione. |
| `Lettura incompleta · da riacquisire` | Nella vista mancavano i campi minimi leggibili (es. tabella coperta o tagliata). | Torna sulla vista in PEF scoprendo tutta la finestra e lasciala riacquisire. Se in banca il campo è davvero vuoto, premi **Accetta così** e indica il motivo: i campi letti valgono e quelli vuoti li correggi a mano in *Dati estratti*. |
| `Letta · pratica da associare` | L'agent attende la conferma del fascicolo. | Resta nella stessa pratica. Mostra un dettaglio con il numero e l'NDG leggibili nella testata blu. Poi ricontrolla la colonna **Pratica**. |
| `Letta · da riacquisire` | La lettura è rimasta senza un fascicolo verificato dopo il cambio di contesto. | Riapri il fascicolo corretto, verifica la testata e mostra di nuovo la vista. Controlla l'esito in **Coda**. |
| `Conflitto · pratica diversa allo scatto` | Il numero pratica o l'NDG della schermata discordano dai dati già riconosciuti. | Confronta entrambi sulla stessa testata PEF. Riapri il fascicolo desiderato e ripeti lo scatto. Se la vecchia lettura è estranea, selezionala e scegli **Escludi questa lettura** indicando il motivo. |
| `Elaborata · identificazione incerta` | Il riconoscimento richiede un controllo. | Confronta numero pratica e NDG nella testata PEF con la riga in **Dati estratti** prima di esportare. |
| `Lettura fallita` / `Tempo di lettura scaduto` | Il lettore OCR non è riuscito a completare lo scatto entro la scadenza. | Riapri la schermata in PEF per sostituire automaticamente la lettura fallita. Se la vista è già acquisita o non si riesce a rileggere, premi **Escludi questa lettura** e indica il motivo. |
| `Accettata incompleta dall’operatore` | Hai accettato una lettura incompleta con **Accetta così**. Selezionandola vedi il motivo. | Nessuna: correggi a mano i campi vuoti, se servono. |
| `Esclusa dall’operatore` | Hai escluso la lettura con **Escludi questa lettura**. Selezionandola vedi il motivo. | Nessuna. |

> **Chiudere una lettura con un motivo:** **Escludi questa lettura** e **Accetta così** chiedono sempre un motivo e firmano la decisione con il tuo nome. La trovi nello **Storico versioni** della pratica, scheda *Decisioni ed esclusioni*, anche dopo un riavvio. Una lettura incompleta non si esclude, perché perderesti anche i campi letti bene. Quando puoi, preferisci una nuova acquisizione della vista.

#### Doppia lettura della nota

**Basta uno scatto.** Per ogni nuova acquisizione di **Note da Richiesta**, automatica o manuale, l'agent legge le stesse righe due volte sul PC. Usa prima l'immagine ingrandita e poi quella originale in scala di grigi. Le note già archiviate restano invariate.

| Immagine ingrandita | Immagine originale | Esito dello scatto |
|---|---|---|
| `125.000 €` | `125.000 €` | Le cifre coincidono. L'agent propone il testo letto sull'originale. |
| `12.500 €` | `125.000 €` | Manca uno zero in una lettura. L'agent scarta la nota di questo scatto. |
| `12,50%` | `12,50` | Manca il segno di percentuale. Scatta lo stesso blocco. |

> **«Nota · verifica cifre e segni» blocca l'export della pratica**, anche dopo il riavvio e in modalità di recupero. Una nota precedente può essere ancora visibile. Modificare la cella non chiude l'avviso. Per questa lettura i pulsanti **Accetta così** ed **Escludi questa lettura** non compaiono.

1. In **Coda → Mostra solo da verificare** individua la sessione e il numero pratica. Dopo un riavvio, scegli quella sessione in **Cattura → Sessione di cattura** e premi **Riprendi**.
2. Riapri la stessa pratica PEF in **Note da Richiesta**. Espandi **Nota della richiesta**. Regola lo zoom finché vedi insieme il numero pratica, il titolo, l'autore, l'ultima riga e il bordo inferiore del riquadro.
3. Lascia ferma la vista per circa 2 secondi. Per uno scatto manuale scegli **Note da Richiesta**, premi **Acquisisci ora** e riporta PEF in primo piano entro 3 secondi.
4. Attendi la fine della lettura. Controlla che l'avviso sia sparito dalle verifiche in **Coda**. Togliendo il filtro, sulla vecchia riga puoi leggere **Lettura sostituita da una nuova acquisizione**.
5. Prima di esportare, confronta tutta la nota in **Dati estratti** con PEF. Lo stesso lettore può sbagliare due volte la stessa cifra o perdere una riga.

Se l'avviso si ripete, lascia la pratica in lavorazione. Comunica all'assistenza la sessione, il progressivo dello scatto e le dimensioni della finestra, senza inviare il testo della nota.

---

### 4.6 Scheda «Mappa»: diagramma del processo e cronologia

Leggi la **Mappa** come un percorso di quattro tappe. Puoi tornare su una tappa per completare una lettura.

**Risultato ricerca ↔ Elenco Soggetti ↔ Gestione Fidi e Garanzie ↔ Note da Richiesta**

Quando scorri fino alla colonna **Creazione** rimani in **Risultato ricerca**. Quando apri la descrizione dell’ipoteca rimani in **Gestione Fidi e Garanzie**. Il programma tiene il conto delle singole viste. Per sapere quale manca, guarda **Cattura → Guida alla pratica**.

In alto trovi la schermata precisa e la stessa indicazione che ricevi in **Guida alla pratica**. Il bordo evidenzia la tappa corrente. Il pallino pieno indica che hai acquisito le viste di base di quella tappa. Controlla in **Coda** le letture da verificare prima di esportare.

Seleziona **Mostra singole viste** per distinguere le nove viste, comprese le descrizioni che compaiono passando il mouse su un dato. Togli la spunta per tornare alla sintesi. La pratica e la cronologia rimangono invariate.

![Esempio del diagramma dettagliato delle viste PEF e della cronologia](img/manuale-utente/06-mappa-processo.png)

- **Schermata sul monitor** mostra la vista riconosciuta e lo stato della lettura. Quando il dettaglio è verificato compaiono anche il numero pratica e gli ultimi valori disponibili di **Stato PEF** e **Fase**.
- **Cronologia** registra l’ora di ogni visita. Tornare su una pagina crea una nuova riga. Se la lettura del testo precisa la vista, per esempio riconoscendo un tooltip, il programma aggiorna la stessa riga.

Per vedere come il programma distingue i passaggi all’interno di una tappa, consulta [la mappa e il grafo operativo della stessa pratica](navigazione-edge.md#i-due-grafi-della-pratica).

---

### 4.7 Blocco di sicurezza «Cattura in pausa»

Con una pratica aperta, l'agent può sospendere i nuovi scatti se passi a un altro programma, salti una vista obbligatoria o la testata mostra dati incompatibili. L'avviso **Cattura in pausa** indica il motivo. Le letture già in coda proseguono.

![Avviso di protezione Cattura in pausa](img/manuale-utente/07-cattura-in-pausa.png)

*Il blocco di sicurezza **Cattura in pausa**: impedisce di attribuire per errore i testi di un altro programma alla pratica BPER aperta.*

#### Ho aperto la pratica sbagliata. Cosa faccio?

1. **Leggi l'avviso.** Se la cattura è in pausa, premi **Verifica e riprendi**. Se hai finito, scegli **Ferma cattura**. Se non è comparso alcun avviso, passa al punto 2.
2. **Riapri il fascicolo giusto.** Mostra tutto il dettaglio PEF sul monitor di cattura. Controlla **N° Pratica** e **NDG** nella stessa testata. Attendi che la **Guida alla pratica** mostri il numero atteso prima di aprire altre viste.
3. **Controlla gli scatti fatti durante il cambio.** In **Coda** confronta **Schermata**, **Stato** e **Pratica**. Attiva **Mostra solo da verificare** e seleziona ogni lettura rimasta in sospeso. Segui l'azione indicata sotto la tabella, come descritto nella [sezione 4.5](#45-scheda-coda-stato-letture-e-gestione-conflitti).
4. **Verifica la riga da esportare.** In **Dati estratti** seleziona il numero corretto. Se l'altro fascicolo ha già una riga propria, puoi lasciarla lì. Il comando **Esporta pratica N** salva la sola pratica indicata sul pulsante.

> **Se il numero coincide ma l'NDG cambia, fermati e verifica la testata.** Una nuova sessione può aggiungere dati allo stesso numero pratica. Se compare **Pratica non completa**, usa **Escludi Sessione N…** solo dopo aver verificato quale sessione appartiene a un altro fascicolo. L'esclusione riguarda tutti i dati di quella sessione per la pratica selezionata.

> **Se devi lavorare in un altro programma**, apri l'Edge Agent e premi **Ferma** (`F9`). Al ritorno, riporta PEF sul monitor di cattura, riprendi la sessione e verifica il numero pratica nella guida.

---

### 4.8 System tray di Windows, notifiche e tema scuro

Cliccare sulla `X` della finestra o sul pulsante **`Riduci in tray`** non chiude il programma, ma lo sposta nell'area di notifica di Windows (accanto all'orologio), lasciando attiva la cattura mentre lavori a tutto schermo sul browser.

#### Colori dell'icona nella system tray

| Colore icona / bollino | Stato dell'Edge Agent |
|---|---|
| **Grigio** (nessun bollino) | Cattura ferma (`Idle`) |
| **Blu con bollino verde** | Cattura attiva e finestra BPER correttamente inquadrata (`In ascolto`) |
| **Blu con bollino ambra** | Cattura attiva ma in attesa della finestra BPER (`In attesa dello schermo…`) |
| **Ambra** | Avviso non bloccante attivo (clicca l'icona per leggere il dettaglio) |
| **Rosso** | Errore critico (es. spazio disco esaurito): la finestra riappare visibile senza sottrarre il focus della tastiera al browser e lampeggia nella barra applicazioni |

Con un clic destro sull'icona nella system tray accedi direttamente a queste opzioni senza aprire file o impostazioni esterne:
- **Apri Edge Agent** / **Nascondi nella barra**
- **Avvia cattura** / **Riprendi cattura** / **Ferma cattura**
- Riga informativa con conteggio pratiche e letture in coda
- **Esporta Excel della sessione di cattura** (per una sessione di pratiche PEF esporta l'ultima pratica lavorata, come **Esporta pratica N**)
- **Silenzia notifiche (30 min)** (sospende gli avvisi informativi e di attenzione, mantenendo attivi solo gli errori critici di salvataggio)
- **Avvia all'accesso di Windows** (attiva o disattiva con un clic l'avvio automatico al login di Windows)
- **Esci** (chiude definitivamente l'applicazione, equivalente a `Ctrl+Q`)

#### Tema chiaro e tema scuro automatici
L'interfaccia si adatta automaticamente al tema di Windows 11/10 (chiaro o scuro), inclusa l'evidenziazione ad alto contrasto delle celle corrette manualmente.

![Scheda Dati estratti in tema scuro](img/manuale-utente/08-tema-scuro.png)

*L'Edge Agent in tema scuro: cambia automaticamente insieme alle impostazioni colore di Windows.*

---

## 5. Tutorial passo-passo: acquisire una pratica BPER dall'inizio all'Excel

Questo tutorial guida nell'acquisizione completa di una pratica in **Nuova PEF 3.0** + **PEF 2.0**, coprendo tutte le 9 viste del catalogo (5 viste base + 4 viste con tooltip facoltativi).

> Prima di iniziare, [sistema le finestre](#21-buone-pratiche-per-la-cattura-in-pef). I 2 secondi indicati nei passi sono orientativi. Se la guida mostra ancora **Vista rilevata**, attendi **In coda** o **Acquisita** prima di cambiare vista.

### Passo 1: avvia l'Edge Agent e accendi la cattura
1. Apri **BPER Edge Agent**, scrivi nome e cognome nella finestra **EdgeAgent · Operatore** e premi **Inizia**. Controlla in alto che compaia `Operatore: <il tuo nome>`.
2. Verifica nella scheda **Cattura** che `Sessione di cattura` sia su **Nuova sessione** (o sulla sessione del giorno che vuoi proseguire).
3. Premi **`Avvia`** (`F9`) e, se lavori su un solo schermo, clicca **`Riduci in tray`** così il browser ha tutto il monitor libero dentro la cornice rossa.
4. Da **BSpace → Le mie procedure**, apri `PEF 3.0 - Pratica Elettronica di Fido`.

![Accesso a PEF 3.0 e Scheda Privati da BSpace](img/guida-pef/bspace-procedure.png)

*Menu «Le mie procedure» in BSpace da cui si apre PEF 3.0.*

> **Nota su Scheda Privati:** *Scheda Privati* è un applicativo separato, non incluso tra le 9 viste riconosciute automaticamente dall'Edge Agent. Nella fase Checklist non viene aperta e le sue 13 colonne nell'Excel restano vuote (possono comunque essere compilate o corrette a mano in *Dati estratti* se necessario).

---

### Passo 2: Elenco Pratiche, colonne principali e colonne estese (viste 1, 2 e 3)
1. Esegui la ricerca in **Ricerca Pratica** per aprire la scheda **Elenco Pratiche**.
2. **Vista 1 (`Risultato ricerca`):** fermati 2 secondi con la barra di scorrimento orizzontale tutta a sinistra, dove sono visibili `NDG`, `Denom.`, `N°`, `Tipo`, `Importo €`, `Stato` e `Fase`.

![Esempio sintetico di Nuova PEF 3.0: Elenco Pratiche](img/manuale-utente/09-pef-elenco-sintetico.png)

*Vista 1 (`Risultato ricerca`) su dati sintetici dell'emulatore: l'agent legge dalla riga dell'elenco `NDG`, `Denominazione`, `N°` pratica, `Tipo`, `Stato`, `Fase` ed eventuali `Evidenze` già visibili.*

3. **Vista 2 (`Risultato ricerca - Colonne estese`):** scorri a destra la tabella di *Elenco Pratiche* finché compaiono nitidamente le colonne `Creazione` ed `Evidenze`, e fermati 2 secondi.

![Colonne estese Creazione ed Evidenze in Elenco Pratiche](img/guida-pef/colonne-estese.png)

*Vista 2: lo scorrimento a destra rende leggibili la data di `Creazione` e le icone/lettere della colonna `Evidenze`.*

> **Controlla la stessa riga.** Se vedi già **Creazione** ed **Evidenze**, verifica nella guida quali viste mancano prima di scorrere. Distingui **Creazione** da **Data Ass./Del.**. Se una pratica in stato **APP** mostra **Fase** vuota, lascia il campo vuoto anche nei dati estratti. Se il nome è troncato, leggilo per intero nella testata del dettaglio.

4. **Vista 3 (`Risultato ricerca - Tooltip mostrata`, *se presente*):** se nella colonna `Tipo` compare un codice con tooltip (es. `BMB`) o nella colonna `Evidenze` compare la lettera `B`, porta il puntatore del mouse sopra quel valore per far apparire il fumetto nero del tooltip e tienilo fermo 2 secondi. Se la pratica non ha tooltip rilevanti nell'elenco, puoi ignorarlo o segnarlo come **`Non applicabile`** nella *Guida alla pratica*. La vista 3 viene registrata quando il tooltip aperto è quello della lettera `B` in `Evidenze` («Origination BSTORE»): l'agent la riconosce dal testo del tooltip. Il tooltip sul codice `Tipo` non cambia la vista: lo scatto resta la vista 1 o 2 in cui compare.

![Esempio di tooltip sulla colonna Tipo (BMB)](img/guida-pef/tooltip-tipo-bmb.png)
![Esempio di tooltip sulla colonna Evidenze (B)](img/guida-pef/tooltip-evidenze-b.png)

*Il tooltip su `Tipo` (`BMB`) mostra la descrizione del tipo di pratica. Per la vista 3 apri il tooltip sulla lettera `B` in `Evidenze`.*

---

### Passo 3: apri il dettaglio PEF 2.0 ed entra in «Elenco Soggetti» (vista 4)
1. Clicca sull'icona `⋮` a fine riga della pratica in *Elenco Pratiche* e scegli **Visualizza Pratica** (oppure **Avvia Lavorazione** se previsto dalla tua operatività): si apre la scheda `PEF 2.0 - Pratica: <numero>`.
2. Nella colonna **Navigatore** a sinistra (sezione *Istruttoria*), clicca su **`Elenco Soggetti`**.
3. **Vista 4 (`Elenco Soggetti`):** fermati 2 secondi con la testata blu della pratica (`NDG: ... | N° Pratica: ...`) e la tabella dei soggetti visibili. L'agent conferma l'identità del fascicolo ed estrae fino ai primi 4 soggetti collegati (`NDG 1..4`, `Denominazione 1..4`, `Ruolo 1..4`) e la `Filiale relazione`.

![Navigatore di PEF 2.0 con i passi di Istruttoria](img/guida-pef/navigatore-richiesta.png)

*Il **Navigatore** a sinistra nel dettaglio PEF 2.0: da qui si passa tra `Elenco Soggetti` e `Gestione Fidi e Garanzie`.*

---

### Passo 4: «Gestione Fidi e Garanzie» e relativi tooltip (viste 5, 6, 7 e 8)
1. Nel **Navigatore** a sinistra clicca su **`Gestione Fidi e Garanzie`**.
2. **Vista 5 (`Gestione Fidi e Garanzie`).** Riporta in alto il riquadro **FIDI**. Mostra le intestazioni e la prima riga dei **fidi proposti**, a sinistra. A destra trovi i fidi in essere. Sposta il puntatore fuori dalla tabella e attendi **In coda** o **Acquisita**. Controlla sulla stessa riga `N° Fido`, `Rapporto`, `Descrizione`, `Scadenza`, `Importo(€)` e `Tipo Op.`.

![Esempio sintetico di PEF 2.0: Gestione Fidi e Garanzie](img/manuale-utente/10-pef-fidi-sintetico.png)

*Vista 5 (`Gestione Fidi e Garanzie`) su dati sintetici: in alto la testata blu con `NDG`, `Denominazione`, `Filiale relazione` e `N° Pratica`; al centro le schede interne e le tabelle `FIDI` e `GARANZIE`.*

3. **Vista 6, descrizione del fido.** Porta il puntatore su **Descrizione** della prima riga proposta. Se compare il fumetto con il testo completo, tienilo aperto fino allo scatto. Poi sposta il puntatore fuori dalla cella.
4. **Viste 7 e 8, garanzie CONSAP e ipoteca.** Nel riquadro **GARANZIE** cerca nella colonna **Fido** lo stesso codice letto sopra. Apri un fumetto alla volta sulla **Descrizione** di quella riga. Per la vista 7 cerca **CONSAP DR BIS**. Per la vista 8 cerca l'ipoteca di primo grado. Controlla che restino leggibili il fumetto, la descrizione breve e la colonna **Fido**.

![Esempio di tooltip sulla Descrizione Fidi](img/guida-pef/tooltip-fido-m-consap.png)

*Vista 6: riquadro tooltip completo aperto sopra la colonna `Descrizione` della tabella `FIDI`.*

#### Due fidi nella stessa pratica

**La prima linea proposta può essere F2.** Nella pratica sintetica `89001003` trovi F2 sopra F1. Leggi il rapporto per intero anche se occupa due righe nella cella.

![Pratica sintetica con F2 sopra F1 e garanzie collegate a linee diverse](img/manuale-utente/14-due-fidi-proposti.png)

| Dove guardare | Che cosa verificare nell'esempio |
|---|---|
| **FIDI**, prima riga | **F2**, rapporto `034 9112 0017 97120032`, descrizione **LAVORI A SAL**, importo **31.000 €**. |
| **FIDI**, seconda riga | **F1** ha un altro rapporto e un importo di **126.000 €**. Questi dati appartengono alla seconda linea. |
| **GARANZIE**, colonna **Fido** | L'ipoteca **G2** indica **F2**. Anche **G1** è un'ipoteca, ma riguarda **F1**. Scegli la riga in base alla colonna **Fido**, qualunque sia l'ordine delle garanzie. |

#### Numero illeggibile o garanzia da verificare

Nella pratica sintetica `89001025` il fumetto **457 - CONSAP DR BIS** appartiene a **F1**. La conferma è nella riga **G1**, accanto a **CONSAP DR BIS**. Il codice `457` descrive la garanzia.

![Descrizione CONSAP DR BIS su due righe, colonna Fido con F1 e fumetto aperto sulla garanzia G1](img/manuale-utente/15-garanzia-consap.png)

| Cosa osservi | Come procedere |
|---|---|
| Il numero della prima linea è vuoto, sembra una **E** o proviene dalla seconda riga. | Riporta **FIDI** in alto e ripeti la vista 5 con il pulsante del numero ben leggibile. Evita di dedurre il codice dalla posizione. Controlla l'esito in **Coda**. |
| Il fumetto è visibile, ma la descrizione estesa manca o contiene parole della riga vicina. | Chiudi il fumetto. Se la vista risulta già acquisita, selezionala nella guida e premi **Da riacquisire**. Controlla la colonna **Fido** e riapri il fumetto tenendo visibile il codice della linea. |
| PEF non mostra quella garanzia o non offre il fumetto. | La vista è facoltativa. Puoi scegliere **Non applicabile** nella guida. Se il fumetto esiste ma è illeggibile, ripeti lo scatto. |

Prima di esportare, apri **Dati estratti → Vai al campo → Gestione Fidi e Garanzie**. Ricontrolla l'intera linea e le descrizioni associate. Se il collegamento resta incerto, lascia la pratica in lavorazione e chiedi una verifica. Usa **Accetta così** per una lettura incompleta solo se hai constatato che il campo è davvero vuoto in PEF.

---

### Passo 5: «Note da Richiesta» (vista 9)
1. Restando in *Gestione Fidi e Garanzie*, guarda la striscia di linguette grigie subito sopra le tabelle (`Gestione Fidi e Garanzie | Note a Istruttoria | Note da Richiesta | ...`) e clicca su **`Note da Richiesta`**.
   > **Attenzione:** apri **`Note da Richiesta`**, non `Note a Istruttoria` (che è una pagina diversa fuori catalogo).
2. Espandi **Nota della richiesta**. Mostra in un solo scatto il numero pratica, il titolo, l'autore, il testo intero e il bordo sotto l'ultima riga. Se serve, allarga la finestra o riduci lo zoom. L'agent non unisce porzioni di testo acquisite scorrendo la nota.
3. Controlla **Coda**. Se la lettura è incompleta, verifica che il riquadro sia visibile per intero e ripeti lo scatto. Se compare **Nota · verifica cifre e segni**, segui la [procedura per la doppia lettura](#doppia-lettura-della-nota).

![Scheda interna Note da Richiesta](img/guida-pef/note-da-richiesta.png)

*Vista 9 (`Note da Richiesta`, con contenuto oscurato): ultima tappa obbligatoria del dettaglio PEF 2.0.*

---

### Passo 6: revisione finale ed esportazione Excel (`.xlsx`)
1. Riapri la finestra dell'Edge Agent, premi **`Ferma`** (`F9`) se hai concluso le pratiche della sessione, e controlla in alto che il contatore indichi tutti i fotogrammi elaborati (es. `6 elaborati su 6`).
2. In **Coda** controlla le letture da verificare. In **Dati estratti** seleziona la riga con il numero pratica e l'NDG attesi. Confronta **Stato** e **Fase** con la stessa riga dell'elenco PEF e i ruoli con i rispettivi soggetti. Verifica che numero del fido, rapporto, importo e garanzie appartengano alla [stessa linea proposta](#due-fidi-nella-stessa-pratica). Confronta la nota con l'originale. Correggi le celle modificabili con un doppio clic e `Invio`.
3. Premi **`Esporta pratica N`** (`Ctrl+E`; per le righe senza numero PEF il pulsante è **`Esporta Excel`**):
   - Se la pratica è completa (viste obbligatorie acquisite o dichiarate non disponibili, nessuna lettura in sospeso o da verificare), scegli la cartella e l'agent salva `pratica-N_vK.xlsx`, con il messaggio *Pratica N esportata come versione K*.
   - La finestra **`Pratica non completa`** elenca cosa manca. La pratica resta in lavorazione senza creare un file parziale. Per un avviso sulle cifre della nota riprendi la sessione indicata in **Coda**. Per gli altri blocchi vedi [4.4](#44-esportare-una-pratica-versioni-pratica-non-completa-e-storico).
4. Il file `.xlsx` generato contiene:
   - il foglio **`Dati Estratti`** con doppia riga di intestazione colorata (gruppo pagina in riga 1 + nome campo in riga 2, con filtro automatico attivo sulla riga 2), una riga sulle 45 colonne canoniche con `NDG` e `DENOMINAZIONE` e le due righe di intestazione bloccate per lo scorrimento in Excel, e il numero pratica annotato come commento sulla cella `NDG`;
   - il foglio **`Versioni`** con le versioni fino a questa, i campi cambiati, le acquisizioni incluse e le sessioni;
   - protezione automatica delle formule (i valori che iniziano con `-`, `+` o `=` vengono salvati come testo puro senza apostrofi visibili e senza alterare gli importi negativi).

> **Nuove catture e riservatezza del file Excel:** se correggi o acquisisci altre schermate dopo aver già esportato, il riepilogo mostra **`modificata dopo l'export`** finché non salvi la versione successiva. A differenza dell'archivio interno dell'agent (cifrato sul PC), il file `.xlsx` esportato contiene dati leggibili in chiaro: salvalo solo nella cartella aziendale autorizzata per le pratiche, evitando percorsi personali o supporti rimovibili non protetti.

---

## 6. Esempi pratici e domande frequenti dell'operatore (FAQ)

### 6.1 Cinque situazioni tipiche di lavoro

#### Esempio 1: due pratiche diverse per lo stesso cliente (stesso NDG)
**Scenario:** lo stesso cliente (`NDG 90000001`) ha due pratiche distinte in elenco: la `99000001` (mutuo in istruttoria) e la `99000055` (fido deliberato).
- **Come si comporta l'agent:** quando apri il dettaglio della `99000001` e poi quello della `99000055`, il numero pratica nella testata PEF distingue i due fascicoli.
- **Cosa vedi:** in **Dati estratti** compaiono due righe separate, entrambe con `NDG = 90000001`, distinguibili tramite la terza colonna bloccata `Numero pratica` (`99000001` e `99000055`). Anche le correzioni manuali e le checklist delle viste mancanti restano indipendenti tra le due pratiche.

**E se hai aperto la seconda pratica mentre l'agent leggeva una nota della prima?**

| Cosa vedi in Coda | Cosa fare |
|---|---|
| La nota riporta la pratica `99000001`, anche se ora vedi la `99000055`. | Lo scatto ha conservato il numero della prima pratica. Verifica il testo nella riga `99000001`. |
| Compare **Da verificare · contesto N** al posto del numero. | L'agent non ha ancora confermato il fascicolo. Leggi lo **Stato**. Il numero del contesto serve a raggruppare gli scatti in verifica. |
| Compare **Letta · da riacquisire**. | Riapri la `99000001`, attendi la conferma della testata e mostra di nuovo **Note da Richiesta**. Controlla l'esito prima di esportare. |

Quando il numero è illeggibile, l'agent può confrontare l'aspetto della testata con quello di una schermata già verificata. Se la nota è in dubbio, confrontala con il testo originale in PEF prima di confermare una correzione.

#### Esempio 2: passare a un'altra pratica e tornare alla precedente
**Scenario:** mentre lavori la pratica `99000001` ti mancano ancora le *Note da Richiesta*, ma passi subito ad aprire la pratica `99000002`; dieci minuti dopo riapri la `99000001`.
- **Come si comporta l'agent:** non appena mostri il dettaglio della `99000001`, la *Guida alla pratica* mostra **`Pratica 99000001 ripresa`**, recupera tutte le viste già acquisite prima (senza chiederti di rifare *Soggetti* o *Fidi*) e ti propone subito **`Prossima vista · Note da Richiesta`**.
- **Anche il giorno dopo:** se riprendi la `99000001` in una sessione nuova, la guida conta le viste acquisite ieri e indica `Pratica 99000001 presente anche in Sessione 1 · …`. In **Dati estratti** la pratica resta una riga sola, e l'export usa i dati di entrambe le sessioni.

#### Esempio 3: lavorare su monitor singolo (o VDI) con lo scatto manuale
**Scenario:** hai un solo monitor su cui girano sia la sessione VDI BPER sia l'Edge Agent, e vuoi forzare l'acquisizione di un tooltip particolare.
1. Apri la pagina BPER nella VDI sotto l'Edge Agent.
2. Nell'Edge Agent (scheda **Cattura**), scegli la vista dal menu **Acquisizione manuale** (es. `Gestione Fidi e Garanzie - Tooltip CONSAP DR BIS`) e clicca **`Acquisisci ora`**.
3. L'Edge Agent si riduce da solo a icona per 3 secondi: sposta subito il mouse sulla descrizione della garanzia per aprire il tooltip e resta fermo finché scadono i 3 secondi.
4. Clicca sull'icona dell'Edge Agent nella barra applicazioni per verificare il messaggio di conferma.

#### Esempio 4: riprendere il lavoro dopo una chiusura imprevista o un riavvio
**Scenario:** Windows si riavvia o la corrente salta mentre avevi 8 pratiche già acquisite nella mattinata, 1 screenshot ancora in lettura e 1 cella che stavi correggendo a mano.
1. Riapri l'Edge Agent accedendo a Windows con lo stesso account utente: le sessioni sono salvate e cifrate automaticamente nel tuo profilo Windows.
2. Lo screenshot che era rimasto a metà viene riletto automaticamente mantenendo il suo numero progressivo originale.
3. Vai in **Dati estratti**: trovi la barra **`Bozza per ...`**; clicca **`Riprendi modifica`** e premi `Invio` per confermare la correzione rimasta aperta.
4. In **Cattura → Sessione di cattura** seleziona la sessione interrotta e premi **Riprendi** (`F9`). Le pratiche si uniscono per numero anche se avvii una **Nuova sessione**. Per risolvere [«Nota · verifica cifre e segni»](#doppia-lettura-della-nota) devi però riaprire la sessione dell'avviso.
5. Se l'agent si era fermato durante un export, lo **Storico versioni** mostra quella versione con `esito non registrato`: esporta di nuovo, la pratica prende il numero di versione successivo.

#### Esempio 5: cambio turno sulla stessa postazione
**Scenario:** Mario Rossi lavora fino alle 14 con l'agent aperto; poi alla stessa postazione si siede Lucia Bianchi.
1. Lucia clicca **Cambia operatore** nella barra in alto e scrive il proprio nome (in alternativa, al prossimo **Avvia** l'agent lo chiede comunque).
2. Da quel momento acquisizioni, correzioni ed export sono firmati *Lucia Bianchi*; quelli della mattina restano firmati *Mario Rossi* nello **Storico versioni**.

---

### 6.2 Risoluzione dei problemi frequenti per l'operatore

#### 1. Postazione a doppio schermo: il bordo rosso circonda l'altro monitor
- **Soluzione immediata:** sposta la finestra del browser o della VDI con BPER PEF dentro il monitor incorniciato dal bordo rosso e tieni la finestra dell'Edge Agent sull'altro schermo (oppure riducila in tray). Se sulla tua postazione serve spostare stabilmente la cornice rossa sul secondo monitor, apri una richiesta al supporto IT senza modificare file nella cartella del programma.

#### 2. La Guida alla pratica mostra «Finestra applicativa non inquadrata» o resta «In pausa»
Se la finestra è **non inquadrata**, riporta PEF in primo piano sul monitor con il bordo rosso e prova a massimizzarla. Se invece compare l'avviso **Cattura in pausa**, premi **Verifica e riprendi** e [controlla il numero pratica in testata](#47-blocco-di-sicurezza-cattura-in-pausa). Se l'avviso rimane, contatta il supporto IT.

#### 3. La pagina BPER è ferma ma l'acquisizione automatica non scatta
1. Controlla in **Coda** se lo scatto è già presente. In **Home** e **Ricerca** è normale che non ci siano scatti. La prima vista utile è **Elenco Pratiche**.
2. Se manca una vista utile, porta PEF in primo piano, libera la testata da eventuali finestre sovrapposte e prova lo zoom del browser al **100%**. Attendi che la pagina sia ferma e controlla la **Guida alla pratica**.
3. Se la vista manca ancora, in **Cattura → Acquisizione manuale** scegli la pagina esatta e premi **Acquisisci ora**. Sullo stesso monitor riporta PEF in primo piano entro 3 secondi. Controlla in **Coda** la schermata e il numero pratica associato.

#### 4. Durante l'esportazione compare «File già presente» o «Salvataggio non riuscito»
- **«File già presente»:** nella cartella scelta c'è già un file con il nome della nuova versione (per esempio copiato da un'altra postazione). L'agent non sostituisce mai un file: premi di nuovo **`Esporta pratica N`** e scegli un'altra cartella.
- **«Salvataggio non riuscito»** (`PermissionError`): la cartella non è scrivibile, oppure per le righe senza numero PEF stai sovrascrivendo un file aperto in Microsoft Excel. Chiudi il file o scegli un'altra cartella e ripeti. Per una pratica PEF la versione fallita resta nello storico come `non riuscita` e il prossimo export prende il numero successivo.

#### 5. Prima dell'export compare «Pratica non completa» o «Letture da verificare»
Apri **Coda → Mostra solo da verificare**. Seleziona la riga segnalata e leggi l'istruzione in basso.

- **Nota · verifica cifre e segni** richiede una [nuova acquisizione della nota nella stessa sessione](#doppia-lettura-della-nota).
- **Per le altre letture** segui la [tabella degli stati](#cosa-significano-gli-stati-in-coda-e-cosa-fare). Usa **Accetta così** per una lettura incompleta solo se il campo è davvero vuoto in PEF. Per una lettura non associabile, fallita o scaduta puoi scegliere **Escludi questa lettura** e indicare il motivo.
- **Per una vista mancante** puoi completare la pratica anche in un'altra sessione. Se la banca non mostra quella vista, nella finestra **Pratica non completa** scegli **`Vista non disponibile: …`** e indica il motivo.

#### 6. Segnalare un'anomalia all'assistenza
- Apri il pannello **Registro attività** in fondo alla scheda *Cattura* per leggere gli ultimi messaggi da riferire all'assistenza (se il supporto IT richiede il registro completo, nella cartella dell'applicazione si trova il file `edge-agent.log`).

---

## Parte II: appendice per supporto IT, analisti e sviluppatori

> **Destinatari:** i capitoli da 7 a 10 sono riservati al personale IT che predispone il pacchetto sulle postazioni, agli analisti e agli sviluppatori. L'operatore del data entry non modifica `config.ini` o `.env` e non utilizza comandi da terminale.

---

## 7. Predisposizione postazione, `config.ini`, `.env` offline e recupero IT

### 7.1 Struttura del pacchetto portable Windows (`EdgeAgent_<data>_OFFLINE.zip`)

L'archivio portable distribuito non richiede Python, diritti di amministratore né accesso alla rete. Estratto in una cartella scrivibile dall'utente (es. `D:\Programmi\EdgeAgent\`), contiene accanto a `EdgeAgent.exe`:
- `Manuale_Utente.pdf` (questa guida completa in formato PDF consultabile offline, rigenerata automaticamente a ogni release);
- `models\` (`dinov3\`, `ocria-nano-rec\`, `lilt\`, `det\PP-OCRv6_det_small.onnx`), verificati con controllo di integrità all'avvio (*preflight*);
- `assets\templates\bper\` (catalogo viste e riferimenti del router);
- `backup\` (cartella locale per la replica in tempo reale `sessions-backup.sqlite3` e lo storico `backup\history\`);
- `config.ini` e `.env` (preconfigurati con i valori predefiniti offline; se `config.ini` o `assets\` mancano, il controllo all'avvio li rigenera dalla copia interna del pacchetto).

### 7.2 Parametri di `config.ini` (configurazione IT della postazione)

Il supporto IT può personalizzare `config.ini` prima del rilascio o su postazioni multi-monitor specifiche:

```ini
[agent]
fps = 3                        # Fotogrammi al secondo
window_title_contains =        # Vuoto = inquadra automaticamente la finestra attiva sul monitor
router = ml                    # Fisso su 'ml' (riconoscimento locale offline DINOv3)
monitor_index = 1              # Monitor da osservare (1 = primario, 2 = secondario...)
show_capture_border = true     # Mostra il bordo rosso sul monitor catturato
close_to_tray = true           # Il tasto X riduce nella system tray invece di chiudere l'app
start_in_tray = false          # Se true, avvia l'agent direttamente nascosto nella system tray
auto_start_capture = false     # Se true, avvia subito la cattura all'apertura dell'app
route_retry_seconds = 1.0      # Intervallo di ricontrollo su pagina non ancora riconosciuta

[debug]
show_llm_tab = false           # Uso diagnostico interno (richiede anche il flag --debug)
```

### 7.3 Variabili `.env` offline (CPU, timeout e percorsi di backup)

L'Edge Agent ignora qualsiasi chiave cloud (`LLM_API_KEY`), ma legge dal file `.env` accanto a `EdgeAgent.exe` eventuali parametri operativi predisposti dall'IT:

| Variabile | Valore predefinito | Funzione |
|---|---|---|
| `EDGE_AGENT_RECOVERY_DIR` | `%LOCALAPPDATA%\MutuiOnline\BPER-EdgeAgent\recovery` | Archivio primario cifrato con Windows DPAPI nel profilo dell'utente Windows. |
| `EDGE_AGENT_BACKUP_DIR` | `backup` (accanto a `EdgeAgent.exe`) | Cartella della replica istantanea (`sessions-backup.sqlite3`) e delle ultime 3 copie storiche aggiornate ogni 15 minuti (`backup\history\`). Può puntare a un secondo disco tramite percorso assoluto. |
| `EDGE_AGENT_OCR_THREADS` | `min(4, CPU)` | Numero di thread CPU usati da ONNX Runtime e LiLT nel processo lettore. |
| `EDGE_AGENT_JOB_TIMEOUT_SECONDS` | `600` | Scadenza in secondi per singolo tentativo di lettura; allo scadere il processo lettore viene riavviato con un nuovo tentativo sullo stesso progressivo. |
| `EDGE_AGENT_PRIORITY` | *(normale)* | Impostato a `above_normal` su Windows assegna priorità CPU superiore alla normale. |
| `EDGE_AGENT_MODELS_DIR` / `EDGE_AGENT_DET_MODEL` | `models\` | Percorsi alternativi dei modelli locali (senza fallback di rete). |

> **Vincolo DPAPI e conservazione dati per il supporto IT:** l'archivio di recupero e le repliche sono cifrati con le chiavi DPAPI dell'account Windows dell'operatore e non hanno scadenza automatica neanche dopo l'export Excel. La postazione deve disporre di spazio disco adeguato e rispettare i tempi aziendali di conservazione delle pratiche; la riapertura ordinaria e l'export d'emergenza richiedono lo stesso account e profilo Windows (o il recupero aziendale delle chiavi DPAPI del profilo in caso di guasto del disco di sistema).

> **Registro delle pratiche e build precedenti:** dalla versione che introduce operatore e versioni, ogni pratica ha nell'archivio cifrato un registro in sola aggiunta, con le voci concatenate da un'impronta. Al primo avvio su un archivio precedente l'agent fa una copia storica, poi numera le letture già presenti. Da quel momento le build precedenti rifiutano l'archivio (*Versione dell'archivio delle sessioni non riconosciuta*): per tornare a una build precedente serve la copia storica fatta prima dell'aggiornamento. Un registro alterato impedisce l'apertura dell'archivio. La conservazione del registro e l'informativa agli operatori sul tracciamento vanno concordate con la banca.

### 7.4 Opzioni da riga di comando, avvio da sorgente e recupero d'emergenza

Su una postazione di sviluppo con Python 3.13 o 3.12 e la cartella `models\`, il launcher `.\run_edge_agent.bat` crea o ripara automaticamente `.venv`, installa `requirements.txt` e avvia `src\edge-agent\edge_agent.py` (avviabile anche con `python main.py --gui`; al primo lancio è preferibile usare `run_edge_agent.bat` o `edge_agent.py`).

Opzioni CLI accettate da `EdgeAgent.exe` e `src/edge-agent/edge_agent.py`:

| Opzione | Effetto |
|---|---|
| `--tray` oppure `--minimized` | Avvia l'applicazione direttamente nascosta nella system tray (la finestra **EdgeAgent · Operatore** compare comunque). |
| `--autostart` | Avvia la cattura subito dopo l'apertura, con il nome dato all'avvio. |
| `--debug` | Mostra il pannello `Diagnostica` del router nella scheda **Mappa** (e la scheda **Debug** se `show_llm_tab = true` in `config.ini`). |
| `--recovery-export "D:\Out" --operatore "Nome Cognome"` | *(Ad app chiusa)* Crea la nuova cartella indicata (che non deve già esistere) e vi salva `riepilogo.txt` più la versione successiva `pratica-N_vK.xlsx` di ogni pratica conclusa, firmata dall'operatore indicato, e `sessione-NNN.xlsx` per ogni sessione conclusa di righe senza numero PEF. Le pratiche non concluse non producono file: il riepilogo le elenca come da riprendere, con i blocchi. Senza `--operatore` (o con un nome vuoto) il comando esce con codice 2 e non crea la cartella. L'ordine delle due opzioni è libero. |
| `--recovery-snapshot` | *(Ad app chiusa)* Crea subito una copia storica verificata in `backup\history\`. |
| `--recovery-restore "COPIA" "NUOVA_DIR"` | *(Ad app chiusa)* Ripristina una copia storica in una cartella nuova ancora inesistente; per aprirla senza sovrascrivere la replica attiva, impostare in PowerShell sia `EDGE_AGENT_RECOVERY_DIR` sia una nuova `EDGE_AGENT_BACKUP_DIR` prima del lancio. Al primo avvio sulla cartella ripristinata l'agent scrive una voce «ripristino» nello storico di ogni pratica, firmata dall'operatore di quell'avvio. |

---

## 8. Uso della GUI desktop Tkinter (`gui_app.py`): estrazione da file

Per estrarre i dati da screenshot statici (`.png`, `.jpg`, `.jpeg`) tramite modelli Vision-LLM cloud (**OpenAI** o **Google Gemini**), configura l'ambiente Python e il file `.env` nella radice del repository:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Imposta in `.env` la chiave `LLM_API_KEY` (con `LLM_PROVIDER=openai` e `LLM_MODEL=gpt-4o`, oppure `LLM_PROVIDER=gemini` e un modello Gemini compatibile; non committare mai `.env` né chiavi API reali in Git), poi avvia:

```powershell
python gui_app.py
```

1. **Scheda `⚙️ Configurazione & Log`:**
   - **`LLM API Key`:** precompilata da `LLM_API_KEY` (o `OPENAI_API_KEY`), modificabile anche a video.
   - **`Provider` e `Modello`:** scegli `openai` (`gpt-4o`, `gpt-4o-mini`, `o1`, `o1-mini`) oppure `gemini` (`gemini-1.5-pro`, `gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-2.0-flash-exp`, `gemini-2.0-flash-thinking-exp`, `gemini-3-flash-preview`, `gemini-3.1-flash-lite-preview`, `gemini-3.6-flash`, `gemini-3.8-flash`). Provider e modello devono appartenere alla stessa famiglia, altrimenti l'avvio viene rifiutato con `ValueError`.
   - **`📁 Seleziona Immagini`** e **`📊 Seleziona CSV Ground Truth` *(opzionale)*:** scegli i file immagine ed eventualmente un `dati.csv` di verifica (`Fotogramma`, `Denominazione da attribuire`, `Valore rilevato`).
   - Premi **`🚀 AVVIA ESTRAZIONE DATI`**.
2. **Scheda `📊 Risultati`:** mostra il riepilogo di chiamate, token, costo stimato in USD, eventuale accuratezza `RAW` / `FILTERED` e l'albero dei valori estratti con confidenza (`0.00`–`1.00`) e tabelle `SOGGETTI`, `FIDI`, `GARANZIE`.
3. **File generati nella cartella corrente:** `poc_outputs_gui.json`, `poc_results_gui.csv` e (se presente il CSV di verifica) `poc_debug_gui.csv`.

---

## 9. Uso da riga di comando (CLI batch `main.py`) ed esempi PowerShell

Il runner CLI elabora in parallelo tutte le immagini di `INPUT_DIR`, confronta ogni campo con la verità di riferimento e produce report di accuratezza e costo.

### Esempio A: esecuzione standard sulla pratica di riferimento (`51350695`)
Con `LLM_API_KEY` configurata in `.env`:
```powershell
python main.py
```
Elabora i 9 screenshot di `data/dataset/pratiche/51350695` confrontandoli con `data/dataset/valori.csv`, stampa accuratezza e costi e salva in `outputs/51350695/` i file `poc_outputs_improved.json` e `poc_debug_improved.csv` (separatore `;`, codifica `UTF-8 BOM` per Excel).

### Esempio B: ridurre i costi usando un modello veloce per il passaggio Anchor
```powershell
$env:LLM_PROVIDER = "openai"
$env:LLM_MODEL = "gpt-4o"
$env:LLM_MODEL_ANCHOR = "gpt-4o-mini"
python main.py
```

### Esempio C: eseguire con Google Gemini 3 e ragionamento rapido (`low`)
```powershell
$env:LLM_PROVIDER = "gemini"
$env:LLM_API_KEY = "AIza..."
$env:LLM_MODEL = "gemini-3-flash-preview"
$env:LLM_THINKING_LEVEL = "low"
python main.py
```

### Esempio D: valutare una cartella personalizzata salvando i ritagli di debug
Prepara una cartella (es. `D:\Lavoro\PraticaTest`) con gli screenshot `.png` e un file `dati.csv` (`Fotogramma,Denominazione da attribuire,Valore rilevato`, dove `Fotogramma` è il nome del file senza estensione `.png`), poi esegui:
```powershell
$env:INPUT_DIR = "D:\Lavoro\PraticaTest"
$env:OUTPUT_DIR = "D:\Lavoro\OutputPraticaTest"
$env:DEBUG_MODE = "1"
$env:DEBUG_SAVE_CROPS = "1"
python main.py
```
In `D:\Lavoro\OutputPraticaTest\debug_crops\` vengono salvati anche tutti i ritagli intermedi (`CONTENT`, `HEADER_IN_CONTENT`, `RETRY_HEADER`, `RETRY_BODY`, `RETRY_FOOTER`).

### Come leggere le metriche della CLI
- **`OK`**: il valore estratto coincide con il valore atteso (dopo normalizzazione di numeri, date, NDG e testi).
- **`OK_NULL`**: il campo è assente nella schermata e il modello lo ha lasciato vuoto.
- **`MISSING`**: il campo era presente nella verità di riferimento ma l'estrazione ha restituito vuoto.
- **`HALLUCINATED`**: il campo era vuoto nella verità di riferimento ma l'estrazione ha prodotto un valore.
- **`WRONG`**: sia verità sia estrazione hanno un valore, ma non coincidono.
- **Differenza tra `RAW` e `FILTERED`:** `RAW` valuta tutte le schermate; `FILTERED` esclude automaticamente eventuali schermate in cui `NDG` o `Denominazione` non corrispondono alla pratica del CSV (`dataset_mismatch_guard`).

---

## 10. Riferimento rapido dei 45 campi estratti

Nell'Edge Agent e nel foglio Excel `Dati Estratti`, i 45 campi canonici (più la colonna `Numero pratica` visibile nella sola tabella dell'app) sono organizzati in 4 gruppi di esportazione:

| Gruppo in tabella / Excel | Vista di origine | Campi inclusi (chiavi dello schema) |
|---|---|---|
| **1. Risultato ricerca** *(9 campi)* | *Nuova PEF 3.0, Elenco Pratiche* (viste 1, 2, 3) e testata PEF 2.0 | `ndg`, `denominazione`, `creazione`, `evidenze`, `fase`, `filiale_relazione`, `stato`, `tipo`, `tooltip_evidenze_b` |
| **2. Elenco Soggetti** *(12 campi)* | *PEF 2.0, Elenco Soggetti* (vista 4) | Fino a 4 soggetti collegati: `ndg_1`..`ndg_4`, `denominazione_1`..`denominazione_4`, `ruolo_1`..`ruolo_4` |
| **3. Gestione Fidi e Garanzie** *(10 campi)* | *PEF 2.0, Gestione Fidi e Garanzie* + tooltip (viste 3, 5, 6, 7, 8) | `n_fido`, `rapporto`, `descrizione`, `scadenza`, `importo_euro`, `tipo_op`, `tooltip_descrizione_bmb` *(letto dal tooltip su `Tipo` in Elenco Pratiche, ma raggruppato qui nell'Excel)*, `tooltip_descrizione_m_consap`, `tooltip_descrizione_consap_dr_bis`, `tooltip_descrizione_ipoteca` |
| **4. Note da Richiesta** *(14 campi: 1 PEF + 13 Scheda Privati)* | *PEF 2.0, Note da Richiesta* (vista 9) + *Scheda Privati* (facoltativa, fuori router live) | `note_della_richiesta` + i 13 campi facoltativi di *Scheda Privati*: `professione_principale`, `tipo_contratto`, `dal`, `datore_di_lavoro_anagrafica`, `retribuzione_annua_netta`, `numero_mensilita`, `nr_altri_componenti_nucleo`, `di_cui_percepiscono_reddito`, `importo_totale_annuo_nucleo`, `rating_ufficiale`, `score_cgs`, `ultima_validazione_scheda`, `note_scheda_privati` |

> Per i dettagli bancari di ogni singolo campo e le casistiche di PEF 3.0 / PEF 2.0 consulta la [Guida al data entry PEF](guida-pef.md) e il [Modello dati](06-data-model.md).

---

## Approfondimenti correlati

- [Guida a PEF BPER: pagine, varianti e regole di data entry](guida-pef.md)
- [Come l'Edge Agent segue la navigazione della pratica](navigazione-edge.md)
- [Recupero delle sessioni, bozze e copie di sicurezza](recupero-sessioni.md)
- [Guida completa alla configurazione e variabili d'ambiente](10-configuration-guide.md)
- [Indice generale della documentazione](INDEX.md)
