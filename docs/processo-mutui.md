# Dall’incarico alla matrice dati

[Apri l’atlante locale](../data/processo-mutui-v1/indice.html) · [Registro degli 11 video](../data/recordings-index-v1/README.md) · [Avvio del simulatore](../bper-emulator/README.md) · [Guida alle viste PEF](guida-pef.md)

Il punto di partenza è la chiave dell’incarico in Q-Task. Il punto di arrivo della Checklist è la rilettura dello stato dopo il controllo dei dati. Il solo download della matrice lascia aperta la questione dell’avanzamento. Se si sta riesaminando un fascicolo già lavorato, il percorso può cominciare direttamente da Compilazione PEF, Attesa delibera o Archiviata.

**Come leggere i riferimenti.** V01–V11 indicano i [nomi di file, le durate e le impronte](../data/recordings-index-v1/video.csv). Le ore sono relative all’inizio di ciascun file. C01–C23 sono i [raggruppamenti di chiavi ricorrenti](../data/recordings-index-v1/pratiche.csv). Gli intervalli fra letture di una chiave possono contenere altre pratiche. Gli identificativi `mutui-…` e i valori numerici degli esempi sono inventati. Ogni registrazione descrive una parte del lavoro. Le regole di delibera, le abilitazioni e i vincoli del sistema bancario richiedono riscontro indipendente.

## 1. Identificare la tipologia su più assi

| Asse | Dove leggerlo | Valori e conseguenze |
|---|---|---|
| Canale | Elenco PEF, colonna Tipo e tooltip | BMB BStore, BMS Standard, BMM Mediatori creditizi. BMB con evidenza BM e testata mediatore è una variante documentata nella [guida `2.2`](guida-pef.md#22-tipologie-di-pratica). In V06 30:00 compare un BMB in una sessione dedicata ai mediatori. |
| Destinazione | Richiesta, proposta, immobile, atto | Acquisto prima o seconda casa, acquisto con lavori, ristrutturazione, surroga. La liquidità è un caso del simulatore. Per il mutuo originario di una surroga conservare le chiavi antecedenti. |
| Soggetti | PEF 2.0, elenco e ruolo, poi documentazione di ogni persona | Un intestatario, due richiedenti, cointestazione e garante sono situazioni distinte. La riga Fondo di garanzia non è una persona da inserire come richiedente. |
| Garanzie | Fidi proposti e garanzie, rispettivi ID, documento del Fondo | Solo ipoteca, ipoteca e Fondo, eventuale fideiussione personale. La percentuale pubblica riguarda il fido. L’ipoteca può avere un altro importo. |
| Erogazione | Nota estesa, perizia, preventivo, contratto | Unica o in più tranche. Per SAL controllare lavori, valore attuale e finale, preammortamento lungo e prima erogazione. |
| Operazione in corso | Stato e fase PEF, incarico Q-Task, proposta | Lavorazione iniziale, attesa, completamento dati, riesame, richiesta di integrazione o consultazione di fascicolo chiuso. Conservare separatamente i tre sistemi di stato. |

Il filtro della versione documentata comprende anche Nuova/Modifica, PEF Fuori Filiale, PEF Leasing, Credito Strutturato, Credit Lombard, Rinnovo Rating/Override, Rating Review, PEF a Banche, Carte di Credito Privati, Digital Imprese e Digital Business. Gli undici video riguardano il perimetro dei mutui. Non è documentata una lavorazione completa degli altri prodotti. BMI resta una lettura storica da identificare. Accollo, liberatoria, frazionamento e successione compaiono fra le regole documentali a V11 28:18. Non si può ricostruire da quella tabella un intero incarico di accollo.

## 2. Grafo e cambi di stato

La figura riassume gli snodi principali. Nell’[atlante](../data/processo-mutui-v1/indice.html) ogni nodo mostra predecessori, scelte, ritorni, controlli, sezioni dati, esempi e fonti. La scheda **Tutti i passaggi** espone l’elenco completo degli archi implementati anche quando un caso ha una sola scelta. Il [JSON](../data/processo-mutui-v1/grafo.json) alimenta lo stesso pannello nel simulatore.

```mermaid
flowchart TD
    Q[Q-Task • ricerca incarichi] --> I[Incarico e stato]
    I -->|Checklist o riesame| B[BSpace • PEF 3.0]
    I -->|Archiviata| A[Consulta pratica e motivazione]
    B --> R[Ricerca per chiave] --> E{Elenco e tabella di attesa}
    E -->|Nessuna corrispondenza| R
    E -->|Stato e fumetto| A
    A --> Q
    E -->|Visualizza o lavora| S[PEF 2.0 • Soggetti]
    S --> G[Segnalazioni e delibere precedenti] --> F[Fidi e garanzie]
    S --> F
    F --> N[Nota richiesta ed estesa]
    F --> D[Gestione documentale]
    N --> D
    N --> P[PriceLab • proposta e condizioni]
    P --> L[Q-Task • finanziamento]
    D -->|Allegato| V[Anteprima o PDF esterno]
    V --> D
    V --> X[Persone, ruoli e IVA]
    V --> Y[Immobile e catasto]
    X --> M[Dati aggiuntivi]
    Y --> M
    L --> M
    M --> C{Variante}
    C -->|Fondo| H[CONSAP e priorità]
    C -->|Lavori| J[SAL e valori]
    C -->|Surroga| K[Mutuo originario e cessione]
    C -->|Base| T[Condizioni e coperture]
    H --> T
    J --> T
    K --> T
    T --> U[Note per ruolo]
    U --> Z[Report e matrice]
    Z -->|Discordanza| M
    Z -->|Carenza| D
    Z --> W[Controllo Checklist]
    W -->|Dati da completare| I
    W -->|Stato successivo rilevato| O[Compilazione PEF]
    O -.->|Simulazione| AT[Attesa delibera]
    O -.->|Fase successiva da verificare| FT[FICS / 5250]
    AT --> E
```

| Stato o combinazione | Riscontro | Come comportarsi nella ricostruzione |
|---|---|---|
| BMB · LAV · VEP | V01 01:22.750, V04 00:36.500, V11 01:02.562 | Leggere prima la riga, poi la testata e i soggetti. Aprire Fidi manualmente non significa aver cambiato fase. |
| BMS · ATT · IST | V02 00:34.250, V03 00:33.688, V09 01:03.250, V10 00:51.000 | Se la prima tabella è vuota scorrere fino alla seconda. Verificare anche la situazione inversa a V11 01:07.812. |
| BMM · ATT → LAV, fase IST | V08 00:46.625 e 16:58.312, C20 | Una sola pratica. Cambiano stato e posizione della riga. L’azione Avvia è una ricostruzione del comando fra i due riscontri. |
| LAV · PRO e LAV · DEL | V05 20:38.938 e 37:47.875 | I due momenti del riesame riguardano contesti distinti. Non usarli come prova di avanzamento della stessa pratica. |
| SOS · IST | V05 46:46.875 | Registrare SOS nell’evidenza. Il filtro conserva la denominazione Sospesa. SOSP appartiene anche a una versione diversa. |
| APP, fase assente | V06 01:25.812 | Lasciare la fase nulla. La consultazione di una riga approvata non implica che l’incarico Q-Task sia chiuso. |
| ABB · IST | V05 06:23.375, V06 11:24.312 e 38:05.125 | Rileggere il motivo del fumetto insieme al codice. In C14 la lettura Q-Task è Attesa delibera, in C18 Archiviata · Abbandonata. Nessun aggiornamento automatico incrociato. |
| Preistruttoria · Checklist → Istruttoria · Compilazione PEF | V01 43:41–43:47, V02 33:37–33:43, V03 37:38–37:46, V04 33:56–34:08, V08 30:13–30:21, V09 24:52–25:03, V10 45:18–45:28, V11 32:27–32:39 | Verificare l’ID incarico prima e dopo. Il controllo di V07 a 48:42 non documenta lo stesso esito. |

I gruppi Richiesta e Parere possono comparire nel Navigatore. I filtri riportano anche Preistruttoria, Valutazione e Completamento. Non attribuire a queste tre voci un codice PEF ricavato da Q-Task. Il codice RESP per Respinta rimane da verificare. Non derivare un esito creditizio da un’icona.

Per passare dalla procedura al singolo dato, aprire la [tabella dei 269 campi](../data/processo-mutui-v1/riscontro-campi.csv). Per ciascuna chiave sono proposti i nodi sorgente, i nodi di destinazione e il controllo, con i tempi della sezione osservata. Ad esempio, `da_04` è l’importo richiesto da confrontare con fido, nota e proposta. `ma_16` è la sua rilettura nella matrice. La cronologia conserva anche gli [intervalli senza identificazione](../data/processo-mutui-v1/cronologia.csv).

## 3. Percorso di lavoro e punti di ritorno

1. **Individuare il fascicolo.** In Q-Task cercare l’ID o la chiave cliente, controllare area, operatore e incarichi collegati. Sul dettaglio tenere a vista il numero pratica BPER. Includere gli archiviati per il riesame. In assenza di risultati controllare filtri e chiave prima di aprire un altro incarico. V01 00:29–00:59.
2. **Leggere la riga giusta.** In BSpace aprire la procedura PEF. Cercare per NDG o numero pratica. Dopo il caricamento verificare entrambe le tabelle. Scorrere le colonne, leggere tipo, Stato, Fase, creazione, filiale ed evidenze sulla stessa riga. Usare Visualizza Pratica per la consultazione. In modalità simulata Avvia Lavorazione su ATT sposta la riga, mentre Assegna cambia il destinatario. Sospendi e Abbandona richiedono il motivo nel simulatore. Questi vincoli di prova non certificano la politica della banca.
3. **Riconciliare la testata.** PEF 2.0 si apre in una scheda di PEF 3.0. Verificare numero pratica nella testata, NDG e denominazione nella barra blu. In presenza di incongruenze interrompere la copia e ritornare all’elenco. Registrare ogni riga dei soggetti con il relativo ruolo. Le quattro posizioni del client sono un limite di esportazione. Controllare eventuali soggetti aggiuntivi.
4. **Leggere credito e note.** Espandere Istruttoria. Confrontare le linee proposte e in essere, identificare la garanzia con il codice del fido. Aprire i tooltip in qualunque ordine. Distinguere Note da Richiesta, Note a Istruttoria e note degli incarichi. Espandere la nota fino all’ultima riga e rileggere cifre e unità. V01 04:12–08:48, V03 01:24, V07 07:12.
5. **Verificare il prezzo.** Dalle procedure BSpace aprire PriceLab, cercare il codice proposta e verificare stato, versione, condizioni e decorrenza. A V01 09:12–12:48 sono visibili ricerca, risultati, PDF e dettaglio. Confrontare istruttoria e incasso con il listino pertinente. DELIBERATA qui è lo stato della proposta commerciale.
6. **Riconciliare gli allegati.** In Gestione Documentale aprire controparte e gruppo. Una riga alternativa richiede il controllo dell’intero gruppo. Il segno di acquisizione non prova la validità del documento. Verificare intestazione, data e periodo. Da anteprima tornare all’elenco o aprire il file esterno. Per un’identità societaria controllare la partita IVA quando pertinente. V03 21:30–21:36 e 28:06–28:54, V06 02:06.
7. **Compilare Q-Task.** In Persone distinguere Aggiungi e Associa. Ripetere indirizzi, documenti e contatti per soggetto. Per ogni immobile conservare progressivo e dati catastali. Quando il modulo si sovrappone alla visura, leggere la finestra attiva e mantenere il collegamento al documento sottostante. V01 15:54 e 29:24, V07 31:00–32:06. In Dati aggiuntivi aprire la variante pertinente e tornare alla fonte per ogni discordanza.
8. **Controllare l’uscita.** Rileggere note Checklist, Fidi e UPC separatamente. Aprire Report Server con l’ID incarico, confrontare matrice, soggetti, beni e importi. Correggere il modulo sorgente prima di rigenerare il riepilogo. Verificare lo stato effettivo dell’incarico. V09 24:00 e V10 44:18–45:28.

## 4. Esempi completi per esercitarsi

La tabella usa la prima serie sintetica. Per ogni riga il percorso comprende ricerca, riscontro di identità, verifiche della variante, data entry se applicabile e controllo finale. Il puntatore alla registrazione identifica la variante o un controllo analogo. I valori e le combinazioni di stato dei casi sintetici non identificano i clienti dei video.

| Caso | Ingresso PEF, capitale, mesi | Dato da riscontrare e operazione | Esito da verificare nell’esercizio |
|---|---|---|---|
| mutui-001 · prima casa con Fondo | BMB B · LAV/VEP · €105.000 · 240 | Da Nota leggere FICS e DESK. F1, Fondo €84.000, ipoteca €189.000. Perizia €130.000. Confrontare proposta e allegati. Compilare finanziamento e garanzia all’80%. V01 06:24 e V08 29:24. | Matrice con €105.000 di capitale. I €273.000 complessivi delle garanzie non sono l’importo richiesto. Verificare passaggio Checklist. |
| mutui-002 · prima casa ordinaria | BMS · ATT/IST · €122.000 · 300 | Cercare nella seconda tabella, leggere nota libera, verificare prezzo €180.000 e perizia €184.000. Associare persona e immobile. V09 01:03 e 24:00. | Campo CONSAP negativo, percentuale vuota. Rileggere matrice e stato. |
| mutui-003 · due richiedenti e lavori | BMS · ATT/IST · €139.000 · 360 | Confrontare due NDG. Verificare lavori €25.000, stima attuale €201.000, finale €226.000, preammortamento 6 mesi. V03 00:33 e V06 13:06. | Se la prima erogazione manca mantenere il punto da integrare. Non ricavare il dato dal costo dei lavori. |
| mutui-004 · seconda casa | BMB B · LAV/VEP · €156.000 · 180 | Verificare la riga «SECONDA CASA» nella nota, perizia €218.000, prezzo €214.000, destinazione e particella. V11 01:02, 03:06 e 11:24. | Confrontare il codice immobile nella matrice. Escludere le voci del Fondo prive di riscontro. |
| mutui-005 · prima casa tramite mediatore | BMM · ATT/IST · €173.000 · 240 | Rileggere ATT e poi LAV sulla stessa chiave, mantenere IST. Verificare mandato, proposta, Fondo €138.400, priorità e ISEE. V08 00:46, 16:58, 29:24. | Mantenere un solo incarico. Distinguere NDG del mediatore, del cliente e del Fondo. Controllare la matrice. |
| mutui-006 · surroga | BMS · ATT/IST · €190.000 · 300 | Perizia €252.000. Confrontare debito residuo con il mutuo originario di €239.000, data di iscrizione e creditore. In caso di cessione riscontrare contratto e decorrenza. V10 29:06 e 44:18, V11 28:18. | Lasciare vuoto il prezzo di acquisto se assente. Non copiare il capitale originario come nuova richiesta. Rileggere note e report. |
| mutui-007 · approvata con mediatore | BMM · APP/fase vuota · €207.000 · 360 | Verificare canale, riferimento produttore e provvigioni con mandato e foglio. Perizia €269.000. V06 01:25 e V09 05:48. | Consultare in lettura. Conservare fase nulla e stato autonomo dell’incarico in Attesa delibera. |
| mutui-008 · abbandono | BMB B · ABB/IST · €89.000 · 180 | Leggere il motivo, aprire Visualizza e verificare che esista solo l’ipoteca di €160.200. V05 06:06–06:23 mostra il motivo relativo alla linea CONSAP. | Confrontare l’archivio Q-Task e tornare alla ricerca. Nessun rilancio automatico. Il codice BMB dell’esercizio è simulato. |
| mutui-009 · ristrutturazione | BMS · SOS/IST · €106.000 · 240 | Stima €168.000, lavori €31.000 e valore finale €199.000. Verificare preventivo, preammortamento e prima erogazione. V05 46:46 e V06 32:54 sono riscontri separati. | Documentare l’integrazione ancora necessaria e conservare la sospensione. |
| mutui-010 · liquidità | BMB B · LAV/PRO · €123.000 · 300 | Esempio del catalogo sintetico. Leggere richiesta, immobile €185.000, ipoteca €221.400 e condizioni. Evitare di compilare un prezzo di compravendita senza atto. | Confrontare fido e matrice in riesame. Non generare una domanda Fondo. |
| mutui-011 · BStore con mediatore | BMB BM · LAV/DEL · €140.000 · 360 | Variante storica della guida. Confermare testata mediatore e modello di nota BStore, perizia €202.000. Ricopiare separatamente proposta e produttore. | Il canale resta BMB. Attesa delibera in Q-Task e DEL in PEF restano due campi. |
| mutui-012 · standard in lavorazione | BMS · LAV/IST · €157.000 · 180 | Confrontare prezzo €215.000, stima €219.000, nota libera e condizioni. V02 05:36 mostra il controllo di importo e prezzo. | Confrontare rata, durata e spese. Dopo la matrice registrare lo stato effettivamente letto. |

Per ripetere una famiglia con clienti diversi si aggiungono 12, 24 o 36 al numero del caso. Le ultime due serie servono rispettivamente per validazione e controllo. Ogni chiave rimane nella propria serie.

## 5. Provenienza dei valori e limiti

Il [dizionario dei campi](../data/recordings-index-v1/campi.csv) elenca 269 voci in 21 sezioni, con chiave, applicativo, condizione e tempi. La [tabella delle fonti](../data/recordings-index-v1/riferimenti_campi.csv) conserva più riscontri per sezione. I 45 campi storici del client comprendono 13 voci facoltative di Scheda Privati. Le altre 224 voci includono etichette ripetute e controlli. Una voce presente nella sezione non è, per questo solo fatto, obbligatoria.

| Sorgente | Destinazione nel grafo | Chiave e controllo |
|---|---|---|
| Incarico e riga PEF | `qcase` ↔ `p1`, `p2`, `p4` | ID incarico, numero PEF, ABI, NDG. Riconciliare prima di copiare. |
| Soggetti e documenti | `people`, `person`, `contacts`, `insurance` | Persona e ruolo. Controllare documento, residenza, famiglia, periodo reddituale, altre entrate e coperture. Distinguere busta paga e reddito annuo. V06 41:42. |
| Nota e proposta commerciale | `loan`, `notes` | FICS, proposta, prodotto, importo e durata in mesi. Confrontare tasso, CAP, commissioni e provvigioni. V01 06:24–12:48. |
| Fido, Fondo e ipoteca | `fund` | Associare la garanzia tramite F1 e leggere i documenti del Fondo. Verificare percentuale, priorità e preventivo notarile se presenti. |
| Visura, perizia e preventivo | `property`, `sal` | Identificare bene e progressivo prima di trascrivere catasto, valori e lavori. Distinguere prezzo, importo finanziato e valore assicurabile. |
| Atto originario e cessione | `transfer` | Debitore, creditore, iscrizione, repertorio, eventuale cartolarizzazione. Verificare atto e annotazione di surroga. |
| Moduli salvati | `reports`, `matrix`, `check` | Tornare al modulo per la correzione, rigenerare il riepilogo e ricontrollare lo stato. |

### Fasi successive e strumenti esterni

Il termine FICS è leggibile a V01 06:24 e 08:00 e a V06 30:24. L’interfaccia 5250 è attestata dai [nove file storici 11–19](../processes/bper-p1/transizioni/). La sequenza ricostruita comprende menu, finanziamento, scelta 30, prestipula, perizia e tassi, oneri, spese, riepilogo e imposta. Il simulatore consente di percorrerla con Invio e di tornare con F12. Il collegamento dalla Compilazione PEF è una scelta didattica. Nessuno degli undici video prova che quell’apertura avvenga in Checklist. Anche GEP, Scheda Immobili e Scheda Privati restano rami separati. Word rimane un controllo sintetico esterno. Il foglio NOTE QTASK a V09 05:48 è Excel.

Il [registro](../data/recordings-index-v1/README.md) descrive i limiti di copertura, inclusi i tratti non riconosciuti. I fotogrammi non mostrano direttamente il contenuto degli appunti, gli automatismi del server o tutte le condizioni di autorizzazione. Prima di trasformare una scelta simulata in un vincolo occorre un riscontro sul caso specifico.
