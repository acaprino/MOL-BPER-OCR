# Riprendere il lavoro dopo un arresto

Una cattura diventa recuperabile quando l’agent ne conferma l’ingresso in coda. Da quel momento puoi passare alla pagina successiva anche se l’estrazione è ancora in corso. Se il processo cade prima della conferma, torna alla schermata in banca e acquisiscila di nuovo.

Il salvataggio comprende il contesto di ogni scatto, il numero pratica già verificato, la revisione del processo e i campi richiesti. Se il computer si arresta mentre leggi la 42 e rimane una cattura della 31 da elaborare, al riavvio quella cattura riparte nel contesto della 31 con le regole dello scatto. Un esito con una testata incompatibile rimane nell’archivio e viene escluso dal fascicolo e dall’Excel.

## Se si interrompe il processo di estrazione

Ogni screenshot accettato ha già una copia cifrata con pagina e progressivo. Il lettore locale elabora uno scatto alla volta. Il timeout parte quando lo scatto raggiunge il lettore. Se il processo termina inaspettatamente, lo smistatore ritenta una volta nella posizione originale. La finestra resta utilizzabile. Se fallisce anche il secondo tentativo, **Coda** segnala l’errore e l’archivio conserva i pixel per il riavvio. Gli esiti già salvati mantengono la loro posizione. [Misure di OCRia-nano e LiLT](ocr-lilt.md)

Per le nuove **Note da Richiesta** in attesa, il salvataggio cifrato comprende anche la finestra originale in scala di grigi. Quando il risultato sostituisce le immagini, l’eventuale avviso **Nota · verifica cifre e segni** resta in Coda. Per risolverlo [riacquisisci nella stessa sessione](navigazione-edge.md#se-la-coda-indica-nota--verifica-cifre-e-segni). Anche l’export di recupero si ferma sulla discordanza. Le note archiviate dalle versioni precedenti non vengono ricontrollate. [Formato e limiti della doppia lettura](adr/0064-doppia-lettura-nota.md)

## Alla riapertura

1. Apri l’agent con lo stesso account Windows e indica il tuo nome nella finestra **EdgeAgent · Operatore**. In **Dati estratti** seleziona la sessione interrotta e verifica la riga della pratica. La riga di una pratica PEF unisce tutte le sessioni che l’hanno letta.
2. Se avevi una cella aperta, scegli **Riprendi modifica** e premi **Invio** per confermare il testo. **Scarta bozza** lo elimina. L’Excel contiene i valori confermati. Durante la digitazione **Salvataggio…** indica che la scrittura è in corso. Un arresto forzato in quell’istante può perdere gli ultimi caratteri. Il testo già confermato su disco è recuperabile. Se la scrittura fallisce, controlla l’ultimo testo salvato prima di reinserire la modifica.
3. In **Cattura** la sessione proposta è **Nuova sessione**: per continuare quella interrotta selezionala nell’elenco, poi avvia la cattura. L’agent chiede di nuovo il nome dell’operatore a ogni avvio di cattura dopo il primo. Apri la pratica nell’applicativo BPER. La guida ritrova le viste acquisite, escluse e riaperte per quel numero pratica. Il riconoscimento della pagina sul monitor riparte dall’immagine attuale.
4. Controlla le viste mancanti e i dati. Attendi gli ultimi risultati prima dell’export definitivo. **Esporta pratica N** scrive una nuova versione `pratica-N_vK.xlsx` solo se la pratica è completa; altrimenti elenca cosa manca e non scrive nulla. La pratica resta in lavorazione nell’archivio e si riprende in seguito, anche in un’altra sessione. [Export per pratica](adr/0056-export-per-pratica-tra-sessioni.md) · [Nessun export parziale](adr/0058-nessun-export-parziale.md) Durante la scrittura dell’Excel puoi continuare a lavorare. I dati arrivati dopo l’inizio del salvataggio restano disponibili per un nuovo export. La chiusura normale attende la fine della scrittura. Se Excel tiene aperto il file precedente, chiudilo e ripeti l’esportazione, oppure scegli un altro nome.

| Interruzione | Cosa recuperi |
|---|---|
| Il processo termina durante una lettura | L’immagine già confermata viene riletta al riavvio con lo stesso progressivo. |
| Un risultato successivo arriva prima di uno precedente | Il risultato completato resta registrato. Appena si risolve la cattura precedente, entrambi tornano disponibili in ordine. |
| La sessione contiene correzioni o una bozza | I valori confermati prevalgono sulle letture successive. La bozza conserva anche il testo ancora da confermare. |
| La copia principale è illeggibile | Se la replica supera le verifiche e corrisponde alla revisione confermata, l’agent recupera e avvisa. In presenza di copie incompatibili conserva i file e interrompe l’apertura. |
| Manca spazio o la replica diventa inaccessibile | La cattura si ferma. Lascia aperta la finestra. Per una pratica PEF completa **Salva copia non registrata…** scrive un Excel marcato NON REGISTRATA; accanto all’archivio resta un promemoria senza valori. Una pratica incompleta non esce. Ripristina l’accesso al disco e riapri l’agent: la copia entra nello storico della pratica. |
| L’agent si ferma durante un export | La versione riservata resta nello storico con **esito non registrato**. Il numero non viene riusato: il prossimo export prende il successivo. |
| Fallisce soltanto una copia storica | La GUI segnala il problema. Controlla lo spazio nella cartella di backup. La replica in tempo reale continua a proteggere le operazioni che l’agent conferma. |

## Dove si trovano le copie

| Impostazione | Utilizzo |
|---|---|
| `EDGE_AGENT_RECOVERY_DIR` | Cartella primaria. Il default Windows è `%LOCALAPPDATA%\MutuiOnline\BPER-EdgeAgent\recovery`, nel profilo dell’operatore. |
| `EDGE_AGENT_BACKUP_DIR` | Il default è la sottocartella `backup` accanto a `EdgeAgent.exe`. Da sorgente è `src/edge-agent/backup/`. Un percorso relativo parte dalla cartella dell’agent anche quando viene avviato da un collegamento. Per una replica su un secondo disco si può impostare un percorso assoluto. |
| `EDGE_AGENT_PRIORITY=above_normal` | Facoltativo su Windows. Richiede priorità CPU superiore alla normale per il processo. La ripresa dei dati funziona anche con la priorità predefinita. |

Nel pacchetto portable trovi `EdgeAgent\backup\` già vuota. L’agent scrive la replica in `backup/sessions-backup.sqlite3` e le copie storiche in `backup/history/`. Se aggiorni un’installazione che aveva la replica accanto all’archivio primario, l’agent la verifica e può usarla per ricostruire i file. Le copie storiche precedenti restano recuperabili dalla loro cartella `history` originale.

## Registro e versioni delle pratiche

Ogni pratica PEF ha nell’archivio cifrato un registro: acquisizioni `g1, g2…`, correzioni con valore prima e dopo, esclusioni e riammissioni di sessione, versioni `v1, v2…` con il loro esito, lo SHA-256 del file e le decisioni su viste e letture in vigore in quel momento, ripristini e copie non registrate. Ogni voce ha data e operatore. Una voce non si sostituisce e non si cancella, e ciascuna contiene l’impronta della precedente: un registro alterato impedisce l’apertura dell’archivio. **Storico versioni** in **Dati estratti** lo mostra in sola lettura. Al primo avvio su un archivio precedente l’agent fa una copia storica, poi numera le letture già presenti. Da quel momento le build precedenti rifiutano l’archivio: per tornare indietro serve la copia storica fatta prima dell’aggiornamento. [Versioni e operatore](adr/0057-versioni-export-acquisizioni-operatore.md)

## Conservazione

L’archivio conserva i dati delle sessioni anche dopo l’export. Per impostazione predefinita non c’è una scadenza delle sessioni. La postazione deve avere spazio sufficiente e le cartelle di lavoro devono seguire i tempi di conservazione stabiliti per le pratiche. Con la configurazione Windows i dati sono cifrati con DPAPI nel profilo dell’utente. Per il recupero ordinario occorrono lo stesso account e la stessa postazione. Se si guasta il disco che contiene anche il profilo Windows, per leggere la replica serve poter recuperare le chiavi DPAPI di quel profilo. L’IT deve verificare questa possibilità prima di considerare coperta la perdita della postazione. [Requisiti di decrittazione Windows](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) L’Excel esportato contiene dati leggibili e va salvato nella destinazione aziendale prevista.

## Esportazione di emergenza

Con l’agent chiuso, da PowerShell nella cartella del progetto, indica una cartella di destinazione nuova e il nome di chi esegue il comando. Senza `--operatore` il comando si ferma e non crea la cartella.

- Ogni pratica PEF conclusa riceve la versione successiva `pratica-N_vK.xlsx`, unita tra le sessioni e firmata dall’operatore indicato. Se l’archivio non scrive, una copia non registrata.
- Una pratica non conclusa non produce file: resta nell’archivio e il riepilogo la elenca come **da riprendere**, con quello che manca. Non esiste un export parziale. [Nessun export parziale](adr/0058-nessun-export-parziale.md)
- Le righe senza numero PEF escono per sessione in `sessione-NNN.xlsx`, solo se la sessione non ha letture in sospeso, da verificare o una bozza su quelle righe; altrimenti sono contate come da riprendere.
- `riepilogo.txt` riporta l’operatore, le letture di ogni sessione e, per pratica, versione e file oppure i blocchi, senza NDG.

Al rilancio normale si completano le letture interrotte e le pratiche da riprendere.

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

Nella cartella ripristinata resta `ripristino.json`. Al primo avvio su quella cartella l’agent scrive una voce **ripristino** nello storico di ogni pratica, firmata dall’operatore di quell’avvio.

Chiudi l’agent prima di cambiare archivio. In una nuova finestra PowerShell seleziona il percorso ripristinato e una **nuova cartella di replica** sul disco di backup. I percorsi delle copie originali restano disponibili per tornare all’ultima versione.

```powershell
$env:EDGE_AGENT_RECOVERY_DIR = 'D:\Lavoro\BPER-ripristinato'
$env:EDGE_AGENT_BACKUP_DIR = 'E:\BPER\backup-ripristinato'
python src/edge-agent/edge_agent.py
```

Per il pacchetto Windows gli stessi argomenti si passano a `EdgeAgent.exe`. Per una prova periodica usa un archivio sintetico e verifica, dopo il ripristino, una cella corretta, una vista esclusa e una cattura rimasta in lavorazione. [Decisione tecnica e test](adr/0039-recupero-sessioni.md)

## Prove di interruzione del 26 novembre 2026

Il 26 novembre 2026, su Windows e Qt offscreen, la prova ha inviato 40 battiture a una cella con 12 nuove immagini sintetiche da 1000 × 700 pixel in elaborazione. Con scrittura sincrona la chiamata di salvataggio nel thread GUI arrivava a 327 ms al 95º percentile. Nella GUI modificata il gestore del tasto ha restituito il controllo in 1,21 ms al 95º percentile, con massimo 1,52 ms. Un timer da 40 ms ha avuto un intervallo massimo di 59 ms. Alla riapertura risultavano salvati tutti i 40 caratteri e i 13 fotogrammi, inclusa la cattura iniziale. Il tempo del gestore misura la reattività della finestra. L’avviso di salvataggio resta attivo durante la scrittura effettiva su disco.

Una prova distinta ha terminato un processo sintetico durante una chiamata all’estrattore. Alla riapertura è ripartita quella sola cattura e il risultato successivo già pronto è ricomparso al proprio posto. I test sull’archivio hanno interrotto il processo anche durante una transazione reale con journal di rollback presente. Su Windows è stato verificato anche il recupero fra i volumi C: e D: dopo l’uscita forzata del processo e la rimozione simulata del file primario. Le prove riguardano l’arresto del processo e la perdita o la corruzione simulata di un file. Il guasto fisico di una postazione resta un caso da verificare sulla configurazione di backup dell’installazione.

Suite completa da sorgente su Windows, con Python 3.11 nell’ambiente di prova: 1.417 test superati, 20 saltati e 9 falliti. Tutti e nove i fallimenti riguardano il simulatore HTTP e il rifiuto del socket di loopback `WinError 10013`. L’avvio Qt offscreen è riuscito sia dall’entry point desktop sia da `main.py --gui`. Il pacchetto distribuibile e la postazione bancaria restano da verificare.
