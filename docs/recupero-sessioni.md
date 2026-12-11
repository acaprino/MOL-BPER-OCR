# Riprendere il lavoro dopo un arresto

Una cattura diventa recuperabile quando l’agent ne conferma l’ingresso in coda. Da quel momento puoi passare alla pagina successiva anche se l’estrazione è ancora in corso. Se il processo cade prima della conferma, torna alla schermata in banca e acquisiscila di nuovo.

Il salvataggio comprende il contesto di ogni scatto, il numero pratica già verificato, la revisione del processo e i campi richiesti. Se il computer si arresta mentre leggi la 42 e rimane una cattura della 31 da elaborare, al riavvio quella cattura riparte nel contesto della 31 con le regole dello scatto. Un esito con una testata incompatibile rimane nell’archivio e viene escluso dal fascicolo e dall’Excel.

## Operatore e registro della pratica

A ogni avvio la finestra **EdgeAgent · Operatore** chiede nome e cognome; **Esci** chiude l’agent senza aprire l’archivio. Il nome si chiede di nuovo prima di ogni cattura e quando riapri l’agent già aperto. Resta visibile nell’intestazione con **Cambia operatore**.

Ogni pratica numerata ha nell’archivio cifrato un registro a cui si aggiungono voci e da cui niente si cancella: acquisizioni (`g1`, `g2`…), correzioni con il valore prima e dopo, viste dichiarate non disponibili, sessioni escluse o riammesse, ripristini ed export (`v1`, `v2`…). Ogni voce riporta data UTC, operatore e utente Windows. Il numero di una lettura non cambia dopo un riavvio. Un numero di versione non si riusa: se un export non riesce, lo storico lo spiega; se manca la conferma, la versione compare con **esito ignoto**. In **Dati estratti**, **Storico versioni** mostra il registro in sola lettura. `edge-agent.log` riporta operatore, pratica, versioni e nomi dei campi, mai i valori né i motivi. [Registro e versioni](adr/0056-registro-della-pratica-e-versioni.md)

Dopo l’aggiornamento a questa versione le build precedenti non aprono più l’archivio, perché non riconoscono le voci del registro. Per tornare indietro serve una copia storica creata prima dell’aggiornamento.

## Se si interrompe il processo di estrazione

Ogni screenshot accettato ha già una copia cifrata con pagina e progressivo. Il lettore locale elabora uno scatto alla volta. Il timeout parte quando lo scatto raggiunge il lettore. Se il processo termina inaspettatamente, lo smistatore ritenta una volta nella posizione originale. La finestra resta utilizzabile. Se fallisce anche il secondo tentativo, **Coda** segnala l’errore e l’archivio conserva i pixel per il riavvio. Gli esiti già salvati mantengono la loro posizione. [Misure di OCRia-nano e LiLT](ocr-lilt.md)

## Alla riapertura

1. Apri l’agent con lo stesso account Windows. In **Dati estratti** seleziona la sessione interrotta e verifica la riga della pratica.
2. Se avevi una cella aperta, scegli **Riprendi modifica** e premi **Invio** per confermare il testo. **Scarta bozza** lo elimina. L’Excel contiene i valori confermati. Durante la digitazione **Salvataggio…** indica che la scrittura è in corso. Un arresto forzato in quell’istante può perdere gli ultimi caratteri. Il testo già confermato su disco è recuperabile. Se la scrittura fallisce, controlla l’ultimo testo salvato prima di reinserire la modifica.
3. In **Cattura**, seleziona la sessione precedente e avvia la cattura. Apri la pratica nell’applicativo BPER. La guida ritrova le viste acquisite, escluse e riaperte per quel numero pratica. Il riconoscimento della pagina sul monitor riparte dall’immagine attuale.
4. Controlla le viste mancanti e i dati. Attendi gli ultimi risultati prima dell’export definitivo. **Esporta Excel** produce `pratica-<N>_v<K>.xlsx` con i dati di tutte le sessioni della pratica e non sostituisce mai un file esistente. Durante la scrittura dell’Excel puoi continuare a lavorare. I dati arrivati dopo l’inizio del salvataggio restano disponibili per un nuovo export. La chiusura normale attende la fine della scrittura. Se Excel tiene aperto il file precedente, chiudilo e ripeti l’esportazione, oppure scegli un altro nome.

| Interruzione | Cosa recuperi |
|---|---|
| Il processo termina durante una lettura | L’immagine già confermata viene riletta al riavvio con lo stesso progressivo. |
| Un risultato successivo arriva prima di uno precedente | Il risultato completato resta registrato. Appena si risolve la cattura precedente, entrambi tornano disponibili in ordine. |
| La sessione contiene correzioni o una bozza | I valori confermati prevalgono sulle letture successive. La bozza conserva anche il testo ancora da confermare. |
| La copia principale è illeggibile | Se la replica supera le verifiche e corrisponde alla revisione confermata, l’agent recupera e avvisa. In presenza di copie incompatibili conserva i file e interrompe l’apertura. |
| Manca spazio o la replica diventa inaccessibile | La cattura si ferma. Lascia aperta la finestra ed esporta su un percorso funzionante i risultati già disponibili. Ripristina l’accesso al disco e riapri l’agent. |
| L’archivio non registra l’export | Nessun file viene scritto. Puoi salvare un Excel marcato NON REGISTRATO; al riavvio successivo l’export entra nel registro della pratica. |
| Fallisce soltanto una copia storica | La GUI segnala il problema. Controlla lo spazio nella cartella di backup. La replica in tempo reale continua a proteggere le operazioni che l’agent conferma. |

## Dove si trovano le copie

| Impostazione | Utilizzo |
|---|---|
| `EDGE_AGENT_RECOVERY_DIR` | Cartella primaria. Il default Windows è `%LOCALAPPDATA%\MutuiOnline\BPER-EdgeAgent\recovery`, nel profilo dell’operatore. |
| `EDGE_AGENT_BACKUP_DIR` | Il default è la sottocartella `backup` accanto a `EdgeAgent.exe`. Da sorgente è `src/edge-agent/backup/`. Un percorso relativo parte dalla cartella dell’agent anche quando viene avviato da un collegamento. Per una replica su un secondo disco si può impostare un percorso assoluto. |
| `EDGE_AGENT_PRIORITY=above_normal` | Facoltativo su Windows. Richiede priorità CPU superiore alla normale per il processo. La ripresa dei dati funziona anche con la priorità predefinita. |

Nel pacchetto portable trovi `EdgeAgent\backup\` già vuota. L’agent scrive la replica in `backup/sessions-backup.sqlite3` e le copie storiche in `backup/history/`. Se aggiorni un’installazione che aveva la replica accanto all’archivio primario, l’agent la verifica e può usarla per ricostruire i file. Le copie storiche precedenti restano recuperabili dalla loro cartella `history` originale.

L’archivio conserva i dati delle sessioni anche dopo l’export. Per impostazione predefinita non c’è una scadenza delle sessioni. La postazione deve avere spazio sufficiente e le cartelle di lavoro devono seguire i tempi di conservazione stabiliti per le pratiche. Con la configurazione Windows i dati sono cifrati con DPAPI nel profilo dell’utente. Per il recupero ordinario occorrono lo stesso account e la stessa postazione. Se si guasta il disco che contiene anche il profilo Windows, per leggere la replica serve poter recuperare le chiavi DPAPI di quel profilo. L’IT deve verificare questa possibilità prima di considerare coperta la perdita della postazione. [Requisiti di decrittazione Windows](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) L’Excel esportato contiene dati leggibili e va salvato nella destinazione aziendale prevista.

## Esportazione di emergenza

Con l’agent chiuso, da PowerShell nella cartella del progetto, indica una cartella di destinazione nuova e il tuo nome. Il comando esporta il prefisso già leggibile di ogni sessione e riepiloga le letture in sospeso, quelle da verificare e le bozze. Ogni pratica numerata esce come versione di tipo «emergenza», `pratica-<N>_v<K>.xlsx`, con i fogli **Stato export** e **Versioni** e la parola `PARZIALE` nelle proprietà; il riepilogo elenca per pratica cosa manca. Se il registro non si scrive, il file si chiama `pratica-<N>_emergenza-non-registrata-<id>.xlsx`. Le righe senza numero pratica escono nel file della sessione, con `-PARZIALE` nel nome se la sessione è incompleta. Al rilancio normale si possono completare le letture interrotte.

```powershell
python src/edge-agent/edge_agent.py --recovery-export "D:\Lavoro\Export-recuperato" --operatore "Nome Cognome"
```

## Recuperare una versione precedente

La replica viene scritta a ogni modifica confermata. La cartella `history` conserva inoltre le ultime tre copie storiche verificate. Durante il lavoro l’agent le aggiorna in background a intervalli di almeno 15 minuti quando ci sono modifiche. La data nel nome della copia è in UTC. Una versione storica può precedere le ultime acquisizioni.

Per creare subito una copia e poi ripristinare una versione precisa, usa una cartella di destinazione ancora inesistente. Sostituisci il percorso di esempio con quello della copia effettiva.

```powershell
python src/edge-agent/edge_agent.py --recovery-snapshot
python src/edge-agent/edge_agent.py --recovery-restore "E:\BPER\backup\history\snapshot-..." "D:\Lavoro\BPER-ripristinato"
```

Alla prima apertura dell’archivio ripristinato l’agent scrive una voce «ripristino» nel registro di ogni pratica, con il nome dell’operatore di quell’avvio.

Chiudi l’agent prima di cambiare archivio. In una nuova finestra PowerShell seleziona il percorso ripristinato e una **nuova cartella di replica** sul disco di backup. I percorsi delle copie originali restano disponibili per tornare all’ultima versione.

```powershell
$env:EDGE_AGENT_RECOVERY_DIR = 'D:\Lavoro\BPER-ripristinato'
$env:EDGE_AGENT_BACKUP_DIR = 'E:\BPER\backup-ripristinato'
python src/edge-agent/edge_agent.py
```

Per il pacchetto Windows gli stessi argomenti si passano a `EdgeAgent.exe`. Per una prova periodica usa un archivio sintetico e verifica, dopo il ripristino, una cella corretta, una vista esclusa e una cattura rimasta in lavorazione. [Decisione tecnica e test](adr/0039-recupero-sessioni.md)
