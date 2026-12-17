# Come l’edge-agent segue la pratica

La scheda **Cattura → Guida alla pratica** risponde a tre domande. Quale vista è sul monitor? Quale gesto conviene fare adesso? Quali viste mancano a questo fascicolo? La guida segue l’operatore anche quando passa direttamente alle note o riapre una pratica precedente. Per i gesti nel gestionale e i valori da copiare vedi la [guida al data entry](guida-pef.md).

Apri **Mappa** per vedere i collegamenti tra le viste, la schermata sul monitor e la **Cronologia**. Ogni ritorno crea una visita. Se l’OCR identifica un tooltip di Gestione Fidi, oppure le colonne finali o il tooltip Evidenze dell’Elenco, aggiorna il nome della visita esistente. Accanto a un dettaglio verificato compaiono il numero pratica e gli ultimi stato e fase PEF disponibili.

Per passare dall’incarico Q-Task alla matrice dati vedi il [processo mutui](processo-mutui.md). Il [grafo dell’esercitazione](../data/processo-mutui/README.md) comprende anche strumenti di consultazione, revisioni e rami successivi. La mappa del client continua a seguire le nove viste di `bper-p1`. In particolare, la comparsa di un documento o di una finestra di inserimento persona non completa una vista mancante.

## Se una lettura non compare nella pratica

1. Apri **Coda** e controlla la riga della cattura. «Navigazione · nessuna pratica individuata» indica che la lettura dell’elenco non identifica un fascicolo. La sola fine dell’OCR non conferma l’attribuzione.
2. Se manca **Colonne estese**, mostra una sola riga con il numero nella colonna **N°** e la data di creazione entrambi leggibili. Allarga la finestra o riduci lo zoom se le colonne fisse coprono parte del numero. Se la guida indica la vista base mentre vedi anche le colonne finali, scegli **Risultato ricerca - Colonne estese** e premi **Acquisisci ora**. Riporta PEF in primo piano entro 3 secondi.
3. Apri il dettaglio della stessa pratica. Verifica in **Coda** il numero assegnato alla lettura. Se resta «Navigazione», controlla di nuovo che il numero sia visibile per intero.

### Se la nota è incompleta

1. In **Note da Richiesta** espandi **Nota della richiesta**. Mostra insieme il numero PEF nella testata, il titolo della nota e il bordo sotto l’ultima riga. Se serve, allarga la finestra o riduci lo zoom.
2. Ripeti lo scatto nella stessa sessione. Se la cattura automatica non parte, seleziona **Note da Richiesta** e premi **Acquisisci ora**. Riporta PEF in primo piano entro 3 secondi. Controlla in **Coda** che la nuova lettura appartenga alla pratica corretta e che abbia sostituito quella incompleta.
3. Prima di esportare confronta il testo con **Dati estratti**, inclusi ultima riga, importi e segni. L’OCR può [alterare singoli caratteri](problemi-edge-agent.md#ea-14) anche con tutto il testo visibile.

Con il [controllo del riquadro](adr/0064-doppia-lettura-nota.md) basta una riga visibile per intero. Da due righe in poi la guida chiede di espandere un pannello chiuso, anche senza barra di scorrimento. Se il testo continua fuori finestra, la lettura resta incompleta.

**Le versioni precedenti possono indicare la pratica come pronta anche con una nota troncata.** Il controllo non ricostruisce le letture già salvate. Per un file prodotto in precedenza, confronta la cella con il testo in PEF e verifica la versione corretta prima della consegna. Vedi la [prova con le due versioni dell’Excel](problemi-edge-agent.md#ripetizione-con-verifica-della-coda-e-dei-file).

### Se la Coda indica «Nota · verifica cifre e segni»

1. Riapri in **Cattura** la sessione indicata in **Coda**. Verifica il numero della pratica. Il client ha scartato il testo di quello scatto perché le due letture differiscono. L’export della pratica resta bloccato anche dopo un riavvio.
2. In PEF espandi la nota, cambia lo zoom mantenendo leggibili la testata e l’ultima riga e acquisisci di nuovo **Note da Richiesta**. Per questa segnalazione non puoi accettare o escludere la singola lettura.
3. Verifica che la riga precedente risulti sostituita. Confronta la nota in **Dati estratti** con PEF, comprese cifre, virgole e percentuali. Se l’avviso si ripete, lascia la pratica in lavorazione e segnala sessione, progressivo e dimensioni della finestra senza riportare il testo.

## Riprendere dopo un blocco

Durante una pratica attiva, un cambio incompatibile di finestra o applicativo, una vista imprevista, un salto con viste obbligatorie mancanti o un conflitto di identità può aprire **Cattura in pausa** a schermo intero. I tooltip sono facoltativi. Da Gestione Fidi puoi passare direttamente a Note da Richiesta.

1. Premi **Verifica e riprendi** per avviare la verifica, oppure **Ferma cattura** per terminare.
2. Porta in primo piano un dettaglio PEF con la testata della pratica leggibile.

Le estrazioni già in coda conservano il contesto dello scatto. Quando il browser viene ridotto a icona, la guida può invece andare normalmente in pausa e riprendere la verifica al ritorno su PEF. [Decisione e test](adr/0043-stato-pratica-e-blocco-cattura.md)

## Vista sul monitor e copertura della pratica

| Situazione | Cosa mostra la guida | Effetto sulle viste mancanti |
|---|---|---|
| Cambiano i pixel | Riconoscimento in corso. Il vecchio NDG può figurare accanto all’elenco come **ultimo NDG**. | L’elenco resta consultabile con la propria identità. |
| Il router riconosce una vista | Nome della vista e attesa di stabilità. | La sola presenza a video lascia la vista da acquisire. |
| La finestra PEF è visibile solo in parte (coperta o fuori dal bordo) | Nome della vista e richiesta di scoprirla tutta. | La vista non viene acquisita finché la finestra non torna intera. |
| Nessuna finestra di sistema e la testa dello schermo non vi trova una pagina del processo ([ADR 0071](adr/0071-la-testa-decide-lo-scatto.md)): un filtro del titolo non trova la finestra, o la finestra è fuori dal monitor, e la testa vede un altro programma, Home o Ricerca. Con il filtro vuoto distribuito un altro applicativo in primo piano è inquadrato: vale la riga sull’altro applicativo. | Processo **in pausa** e avviso «Finestra applicativa non inquadrata». Il monitor intero è letto solo dalla testa e non viene acquisito. Lo scatto manuale resta disponibile. | Nessuna vista viene acquisita finché la finestra non torna. Se tornano gli stessi pixel, la visita riprende com’era. Il dettaglio di un’altra pratica apre una nuova selezione, come dopo un fotogramma non riconosciuto. [ADR 0050](adr/0050-vista-gestione-fidi-letta-dal-testo.md) |
| L’inquadratura è di un solo colore: monitor vuoto, o pagina in caricamento a schermo intero | Processo **in pausa**. Il fotogramma non va al riconoscimento. | Se tornano gli stessi pixel, la visita riprende com’era. Una pagina in caricamento dentro una finestra del browser, con la barra visibile, non è vuota: viene rifiutata come pagina fuori processo, e la vista che torna può essere acquisita di nuovo. [ADR 0050](adr/0050-vista-gestione-fidi-letta-dal-testo.md) |
| Il browser è ridotto a icona | Processo **in pausa**. | Al ritorno su PEF il processo ricontrolla il numero pratica. |
| Un altro applicativo è davanti durante una pratica attiva | **Cattura in pausa** con scelta di ripresa o arresto. | La verifica della testata precede le nuove acquisizioni. |
| Il fotogramma stabile entra nella coda | Estrazione in corso. L’operatore può proseguire. | La visita rimane pendente. |
| L’estrazione termina e sono disponibili i risultati precedenti | Vista acquisita se l’identità è verificata e i campi minimi sono leggibili. In caso di lettura incompleta la guida chiede una nuova acquisizione. | La copertura avanza con le letture complete. |
| La pagina è estranea, illeggibile o l’estrazione fallisce | Richiesta di mostrare PEF o di riprovare. | La copertura già confermata resta disponibile. |
| Si apre un secondo fascicolo e poi si torna al primo | Copertura del numero pratica nella testata del dettaglio. | Ciascuna pratica conserva le proprie viste acquisite e non applicabili nella sessione. |

## Quando cambia la pratica

Se passi direttamente da una finestra PEF a un’altra, controlla il **numero pratica** nella guida. Quando il numero corrisponde a un fascicolo già aperto, la guida indica **Pratica ripresa** e suggerisce la prima vista utile tra quelle ancora da acquisire. Le elaborazioni avviate nell’altra finestra proseguono con il loro progressivo originale.

Su Windows il worker controlla la finestra sul monitor scelto prima e dopo lo scatto. Un cambio di finestra o del titolo della sessione VDI, un’interruzione della cattura o una pausa di almeno un minuto richiedono una nuova verifica. Uno scatto durante il passaggio viene ripetuto. Il titolo rimane in memoria. Se la VDI cambia contenuto dentro la stessa finestra, l’identificazione si basa sulla testata PEF leggibile. Quando il numero già salvato compare con un NDG diverso, la guida chiede di verificare entrambi e i dati in conflitto rimangono fuori dall’Excel.

Se il monitor indicato in `monitor_index` non è collegato, la cattura va in pausa con l’avviso **Monitor non disponibile** e non usa un altro schermo. Il bordo rosso non compare. Durante una pratica verificata il cambio blocca la cattura come un cambio di finestra. La cattura riprende da sola quando il monitor torna disponibile.

| Cosa fa l’operatore | Cosa succede ai dati |
|---|---|
| Torna in ricerca, scorre i risultati o apre un tooltip dell’elenco | Il fascicolo precedente resta disponibile. Una riga di elenco con numero pratica leggibile può contribuire a quel fascicolo quando il suo dettaglio viene aperto. |
| Seleziona una riga e apre il dettaglio PEF | La guida attende il numero pratica della testata. Un numero nuovo apre una nuova riga e una checklist propria, anche per lo stesso NDG. Riaprire un numero già lavorato recupera la sua checklist. |
| Acquisisce le Note mentre il numero pratica è illeggibile | La lettura resta salvata. Se la pratica è già verificata, l’associazione può usare la corrispondenza tra le impronte delle due testate. In **Coda** le letture prive di riscontro rimangono da verificare. |
| Si passa a un altro risultato prima di identificare la visita | La nota incerta rimane nell’archivio della sessione e fuori dall’Excel. In **Coda** compare **Letta · da riacquisire**. Riaprire il fascicolo corretto e riacquisire la nota. |

**Esempio.** La pratica 31 e la 42 hanno entrambe NDG 100. Accodi le Note della 31 e passi alla 42. In **Coda → Pratica** le Note conservano il numero 31. Anche se la 42 termina prima, il risultato verificato delle Note aggiorna la 31. Riaprendo la 31 ritrovi le sue viste mancanti. In **Dati estratti** usa la colonna fissa **Numero pratica** per distinguere le due righe. In Excel trovi il numero nel commento alla cella NDG.

Per ogni scatto l’agent salva subito la sessione, il progressivo e il contesto di acquisizione. Se conosce già il numero pratica lo salva insieme ai pixel. Al primo scatto di una nuova selezione la coda mostra **Da verificare · contesto N**. La prima testata valida identifica il fascicolo per quel contesto. Se una testata successiva indica un altro numero dentro la stessa VDI, l’esito compare come **Conflitto · pratica diversa allo scatto**. Lascia visibile la nuova pagina perché venga riacquisita nel proprio contesto. Le letture anonime rimaste nel vecchio contesto non seguono la nuova pratica. Il recupero dopo un arresto applica le stesse regole.

L’agent osserva le schermate. Il passaggio dall’elenco al dettaglio segnala l’apertura di un risultato. Se l’elenco passa troppo velocemente, due numeri pratica diversi nelle testate permettono comunque di distinguere i fascicoli. Una lettura senza numero interposta tra due fascicoli diversi rimane da associare. Nell’elenco con più righe, apri quella corretta e mostra il dettaglio. Le sessioni storiche che registravano soltanto l’NDG conservano il raggruppamento originario.

## Come sceglie il passo successivo

Il catalogo PEF distingue le viste base **1, 2, 4, 5, 9** e quattro viste condizionali con tooltip **3, 6, 7, 8**. Il registro fornisce nomi e ordine. Per ciascuna vista aperta, la guida privilegia le operazioni che si raggiungono con meno cambi di contesto.

| Distanza dalla vista corrente | Esempio |
|---|---|
| Stessa pagina e stessa scheda interna | Da Fidi al tooltip della descrizione |
| Stesso passo del Navigatore, altra scheda interna | Da Note da Richiesta alla scheda Fidi |
| Stessa scheda applicativa, altro passo del Navigatore | Da Elenco Soggetti a Gestione Fidi e Garanzie |
| Altra scheda applicativa | Dal dettaglio a Elenco Pratiche per recuperare Creazione |

A parità di distanza, una vista base precede un tooltip. L’ordine di catalogo risolve l’ulteriore parità. **Non applicabile** esclude un tooltip per il solo fascicolo selezionato. **Ripristina** lo rende nuovamente disponibile. Riaprire davvero quel tooltip e acquisirlo ne conferma la presenza anche dopo un’esclusione. Il suggerimento è un aiuto per l’operatore. La classificazione del frame usa ciò che è visibile. [Registro del processo](../processes/README.md)

## Risposte tardive, arresto e tabella

- Se una pagina figura acquisita per errore, selezionala e premi **Da riacquisire**. La guida riapre la vista per quella pratica fino alla prima cattura successiva confermata. I risultati già in coda al momento della scelta lasciano la vista aperta. Le celle estratte si verificano e correggono in **Dati estratti**.
- Il worker associa ogni invio a sessione, numero progressivo e visita. Una risposta tardiva aggiorna la copertura nella sequenza originale. Solo la risposta della visita attuale può cambiarne lo stato sul monitor. [Ordine di acquisizione](adr/0046-processo-locale-di-estrazione.md) · [Esito per visita](adr/0014-acquisizione-per-visita-con-esito.md)
- **Ferma** disabilita i comandi di cattura mentre la finestra continua a rispondere. Una chiamata al router già iniziata può durare fino alla risposta o al timeout. Alla fine del worker la GUI riabilita **Avvia** e conserva la lista delle viste aggiornata fino all'arresto. Le estrazioni già accodate possono ancora aggiornare **Dati estratti**. Alla chiusura l'operatore decide cosa fare delle sessioni da esportare.
- La tabella riceve i risultati pubblicati in ordine. Se è nascosta, prepara l’aggiornamento per quando viene aperta. Se è visibile, riunisce i risultati arrivati insieme e aggiorna le righe cambiate. Un editor di cella aperto mantiene la precedenza sul ridisegno.
- Con **Acquisisci ora** sullo stesso monitor, l'agent si riduce a icona e attende tre secondi. Porta PEF in primo piano e rendi visibile la finestra intera fino allo scatto. Riapri l'agent dalla barra delle applicazioni per leggere l’esito vicino al comando. Il **Registro attività** conserva le ultime 1.000 righe nella GUI.
- In **Coda**, attiva **Mostra solo da verificare** per vedere tutte le letture che bloccano l’export della propria sessione. Una nuova acquisizione con dati della stessa pratica verificata e della stessa vista sostituisce la lettura fallita. Se una cattura resta senza attribuzione possibile, in conflitto, fallita o scaduta, selezionala e scegli **Escludi questa lettura**. Se una lettura è incompleta perché in banca il campo è davvero vuoto, scegli **Accetta così**: i campi letti valgono e quelli vuoti si correggono a mano. Entrambe chiedono un motivo, firmato dall’operatore e visibile nello Storico versioni. Per **Nota · verifica cifre e segni** serve una nuova acquisizione valida nella stessa sessione e revisione della pratica. [Chiudere una lettura da verificare](adr/0058-nessun-export-parziale.md)
- All’avvio **Cattura** propone **Nuova sessione**; le sessioni recuperate restano nell’elenco con la data. **Dati estratti** mostra la sessione di cattura finché ne scegli una espressamente; ogni nuovo avvio di cattura torna a mostrarla. Se consulti un’altra sessione durante la cattura, una barra lo indica e **Mostra la sessione di cattura** ti riporta lì.
- Per una pratica PEF, **Esporta pratica N** scrive un solo Excel con i dati di tutte le sessioni che l’hanno letta, versionato (`pratica-N_vK.xlsx`). Se la pratica non è completa, il dialogo **Pratica non completa** elenca cosa manca e offre **Vista non disponibile: …** ed **Escludi Sessione N…**, ciascuno con un motivo obbligatorio. Non esiste un export parziale: la pratica resta in lavorazione e si esporta quando è completa. [Nessun export parziale](adr/0058-nessun-export-parziale.md) La Guida alla pratica mostra in quali altre sessioni compare la pratica e cosa manca all’export completo. [Export per pratica](adr/0056-export-per-pratica-tra-sessioni.md)
- Per le righe senza numero PEF, **Esporta Excel** usa la sessione mostrata nella scheda da cui lo avvii. Con letture in sospeso o da verificare non scrive nulla: attendi o controlla la Coda, poi esporta. Quando arrivano dati nuovi, accanto all’export compare **Excel da aggiornare**. [Verifica e completezza](adr/0058-nessun-export-parziale.md)

La Scheda Privati contribuisce ai 45 campi ma ha un proprio applicativo e resta fuori dalle nove viste del router. I suoi 13 campi sono facoltativi: nella fase Checklist la Scheda non si apre e restano vuoti ([guida, capitolo 5](guida-pef.md#5-scheda-privati)). Alla riapertura la guida recupera le visite e le decisioni per fascicolo. Attende una nuova immagine per identificare la pagina attualmente sul monitor. Il corpus HD è un riferimento per i viewport. I nuovi candidati per lo schermo intero seguono il [contratto desktop-multiapp](adr/0077-desktop-multiapp.md). [Ripresa della sessione](recupero-sessioni.md) · [Benchmark del router](../models/README.md#confronti-storici-dei-router)

## Ripetere il cambio di pratica

Lo [scenario ritorno-pratica](../bper-emulator/live_scenarios/ritorno-pratica.json) passa dalle Note ai Fidi, apre i tooltip, cambia NDG e rientra nella prima pratica. Per generare una registrazione nuova su una postazione con il simulatore, eseguire dalla radice:

```powershell
python bper-emulator/live_test.py record --scenario bper-emulator/live_scenarios/ritorno-pratica.json --out outputs/ritorno-pratica --db outputs/ritorno-pratica.sqlite3
python bper-emulator/live_test.py replay --recording outputs/ritorno-pratica --out outputs/ritorno-pratica-report
```

In `report.md` confrontare per ogni sosta la vista attesa, la classe adottata e le viste mancate. Il punteggio del replay accorpa le tre varianti di Elenco Pratiche. Per verificare lo scorrimento e il tooltip occorre controllare anche la colonna **Adopted as**. I valori iniettati dal simulatore verificano il raggruppamento per numero pratica, anche con lo stesso NDG.

### Riscontro del 26 novembre 2026

Su una registrazione ricomposta da due pratiche sintetiche nella finestra 1912 × 1030 al 90%, il worker ha ricevuto 204 fotogrammi a 3 fps. Il confronto usa le stesse 16 soste in PEF, di quattro secondi ciascuna, con un ritorno da Note a Fidi e il passaggio dalla prima pratica alla seconda e di nuovo alla prima. Una sosta aggiuntiva sulla Home è rimasta fuori dal catalogo in entrambe le prove. Per isolare la navigazione, il simulatore ha fornito i valori estratti.

| Esito del classificatore locale | Prima | Dopo |
|---|---:|---:|
| Variante della schermata esatta | 4 | 4 |
| Elenco Pratiche corretto, variante di scorrimento o tooltip errata | 4 | 4 |
| Vista Fidi o Garanzie classificata come Note | 4 | 0 |
| Vista rimasta da riconoscere | 4 | 8 |

La correzione evita di segnare Note come acquisita sulla base di una tabella finanziaria. Il riconoscimento automatico di Soggetti, Fidi e delle singole varianti di elenco su finestra larga richiede ancora lavoro. Sulle nove immagini di dettaglio delle due pratiche reali di controllo, la correzione ha tenuto entrambe le vere Note e ha portato da sette a zero le altre pagine classificate come Note. [Confronto storico DINOv2](../models/README.md#confronti-storici-dei-router)

In una prova separata con finestra Qt, worker e classificatore reali, la sorgente video riproduceva le viste di riferimento e l'estrattore forniva due NDG sintetici. La sequenza **Note A → Fidi A → Soggetti B → Note A** ha ripristinato le due viste della pratica A e ha prodotto due righe nell'Excel esportato. Questa prova verifica l'identità e la navigazione della GUI. La lettura dei valori bancari ha un proprio [protocollo di valutazione](ocr-lilt.md).

Una prova aggiuntiva sul formato largo ha usato un ritaglio guidato dalle intestazioni. Ha recuperato tre soste sintetiche su Soggetti, ma nessuna delle due schermate Soggetti reali di controllo ha raggiunto il margine di accettazione di 0,10. Per la stessa vista Fidi senza popup, due ritagli hanno indicato due tooltip diversi.

Con la localizzazione dal contenuto e il ripiego sul ritaglio sinistro per finestre larghe, le finestre ridimensionate fino a `1600 × 900` (zoom nativo) sono localizzate e riconosciute automaticamente senza scatto manuale (nel corpus del simulatore: 38/38 gruppi pagina a `842 × 617`, `1024 × 700`, `1280 × 897` e `1600 × 900`). **Acquisisci ora** resta necessario come ripiego sul formato largo VDI ridotto al 90% (`1912 × 1012`) e quando una variante di tooltip non raggiunge il margine di accettazione.

## Affidabilità della firma di testata

Sui 240 screenshot dell’archivio il confronto sul grezzo costa circa 6 ms per frame. Nessuna delle 9.149 coppie di pratiche diverse ha prodotto «stessa», incluse pratiche sintetiche con una cifra diversa. Sulle catture stabili della stessa pratica non sono emersi falsi «diversa». Sulle nove pratiche ricampionate a ogni scatto ne sono emersi 96 su 103 coppie. Per questo la [firma](adr/0043-stato-pratica-e-blocco-cattura.md) può frenare un’unione, senza imporre da sola un cambio pratica. In VDI controllare le distanze dei rifiuti nel log.
