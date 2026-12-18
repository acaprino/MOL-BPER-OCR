# Registro problemi Edge Agent

Prima rilevazione del 13 dicembre 2026 su Windows, ramo `develop`, base `ce961d4`. Le schede distinguono il danno osservato dalla sua possibile causa. I [cinque giri con l’emulatore](#come-ripetere-il-collaudo) e le [prove sui sorgenti](#riparazione-e-prove-di-regressione) sono le evidenze di partenza.

**Non distribuire lo ZIP del 13 dicembre identificato in [EA-01](#ea-01).** La riparazione della cartella installata ha ripristinato le acquisizioni. Le correzioni nei sorgenti attendono la verifica su un nuovo eseguibile.

**Prima di consegnare un Excel, confrontare la nota con il testo originale fino all’ultima riga.** In `sim-005` è bastata l’anteprima per far risultare la pratica completa. Espandere «Nota della richiesta», riacquisirla e controllare la nuova versione come indicato nella [guida operativa](navigazione-edge.md#se-una-lettura-non-compare-nella-pratica).

## Priorità di intervento

| Rischio | Schede |
|---|---|
| P0 · Nessuna acquisizione o mancato avviso | [EA-01 · ZIP incompleto](#ea-01) · [EA-02 · Falsa partenza](#ea-02) |
| P0 · Dati persi o presentati come completi | [EA-11 · Nota troncata](#ea-11) · [EA-14 · Cifre e lettere errate nella nota](#ea-14) · [EA-16 · Righe perse su finestre larghe](#ea-16) · [EA-09 · Messaggio di successo](#ea-09) |
| P0 · Vista errata o pratica bloccata | [EA-04 · Elenco e tooltip](#ea-04) · [EA-05 · Numero coperto](#ea-05) |
| Beta PEF · Integrità e inquadratura | [EA-19 · Garanzia di un altro fido](#ea-19) · [EA-20 · Bordi di tabelle e finestre sovrapposte](#ea-20) · [EA-21 · Note a Istruttoria](#ea-21) |
| Lettura da verificare prima del rilascio | [EA-03 · Finestra estranea](#ea-03) · [EA-10 · Tooltip senza valore](#ea-10) · [EA-12 · Campi assenti](#ea-12) |
| Testo e riconoscimento del pannello | [EA-13 · Nota breve](#ea-13) · [EA-15 · Titolo letto male](#ea-15) |
| Avvio e diagnostica | [EA-06 · Attesa](#ea-06) · [EA-07 · Secondo avvio](#ea-07) · [EA-08 · Sequenze lunghe](#ea-08) · [EA-17 · Chiusura del lettore su Linux](#ea-17) |
| Strumenti di collaudo | [EA-18 · Scatto prima del riconoscimento](#ea-18) |

Per i casi **P0** la raccomandazione è sospendere il rilascio fino alla prova di chiusura. Ogni scheda indica cosa è stato osservato e cosa resta da dimostrare.

## Prima del prossimo rilascio

### EA-01

**Nessuno scatto dal pacchetto Windows** · Riparato in locale, sorgenti corretti in `2755cb4`.

Due sessioni con zero letture. Nel registro comparivano `operator torchvision::nms does not exist`, `disabled=True` e zero prototipi. Mancavano sette binari nativi di TorchVision sia nella cartella sia nello ZIP. Il loro [ripristino a parità di eseguibile](#riparazione-e-prove-di-regressione) ha riattivato la cattura.

| File del 13 dicembre 2026 | SHA-256 |
|---|---|
| `EdgeAgent_2026-12-13_OFFLINE.zip` difettoso | `3c56fd90f266c1be4345bb10099abdca389c13446321111a09ec0b9e9b40bbdb` |
| `EdgeAgent.exe` nella cartella riparata | `366eb86a7d435356b94cde7f20f086700fed378c77f0557cf9af6be876215ba1` |

- **Lezione** — PyInstaller può includere il codice Python e omettere le librerie caricate a runtime. Il [test dello ZIP](../tests/test_portable_backup.py) verifica il rifiuto se manca `_C*.pyd`, la conservazione del vecchio archivio e l’inclusione delle due varianti note. Usa file di prova e non ne verifica il caricamento.
- **Prova di chiusura** — Estrarre lo ZIP candidato in una cartella vuota su Windows senza ambiente Python. Usare i modelli inclusi. Devono caricarsi le nove viste e un dettaglio PEF deve entrare in Coda e comparire sulla pratica attesa senza aggiunte manuali.

### EA-02

**Cattura apparentemente attiva senza riconoscimento** · Sorgenti corretti in `2755cb4`.

Dopo l’errore EA-01 il ciclo annunciava ancora 3 fotogrammi al secondo. Solo il Registro attività espanso mostrava la causa. Il worker accettava un classificatore costruito ma disabilitato.

- **Lezione** — Verificare che il riconoscimento sia utilizzabile prima di avviare gli scatti. Il [test di avvio](../tests/test_capture_resilience.py) rende indisponibile a turno TorchVision e il router. Richiede un unico avviso critico, zero scatti e arresto atteso.
- **Prova di chiusura** — Avviare una seconda copia di prova priva dell’estensione. Con il registro chiuso deve apparire «Riconoscimento pagine non disponibile». Verificare la causa in `edge-agent.log`. La cattura deve restare ferma senza riavvii. Ripetere EA-01 sulla copia integra.

### EA-03

**Possibile riconoscimento fuori da PEF** · Da confermare.

Nel passaggio dal terminale al browser sono comparsi candidati «Colonne estese» su un’area di circa 1129 × 635. La finestra esatta al momento della decisione resta da accertare. Nessuna immagine è entrata in Coda in quell’intervallo.

- **Lezione** — Distinguere candidato, scatto ammesso e registrazione. I [test del router](../tests/test_dinov3_router.py) coprono monitor vuoto e pagine fuori catalogo. Il cambio di primo piano con contenuto estraneo richiede una prova dedicata.
- **Prova di chiusura** — Alternare PEF e finestre con solo contenuto sintetico, tenendole ferme oltre la soglia di stabilità. Correlare orario, tipo di finestra, area letta e decisione. Zero immagini estranee accodate o attribuite. Se ne entra una, interrompere la prova e registrare il caso come P0.

### EA-04

**Aggiornamento del 17 dicembre 2026.** Nell’Elenco il decoder usava anche l’intestazione di una tabella vuota sopra quella della pratica. La correzione in `657f307` recupera 15 campi su 485 a parità di parole OCR e ruoli LiLT. Il [riscontro per campo](../models/pef-beta/field-check.json) separa recuperi e codici da verificare. Testare anche la seconda tabella dopo lo scorrimento.

**Vista dell’Elenco errata al cambio di inquadratura** · P0 · Corretto nei sorgenti il 15 dicembre 2026, da verificare su Modal e sul pacchetto.

In Edge massimizzato le viste 1, 2 e 3 sono state tutte chiamate «Colonne estese». In F11 l’elenco scorso è stato classificato una volta «Gestione Fidi e Garanzie». Nei giri C e D la vista 3 con tooltip è stata salvata come 2.

**Causa dimostrata.** Il difetto si riproduce con l’emulatore e il router distribuito. In una finestra con una barra in alto il router leggeva l’intera finestra, barra compresa, mentre la testa è addestrata sulla sola pagina. Nel collaudo la barra era quella di Edge, ma vale per qualsiasi programma ospiti la pagina. Le tre viste dell’Elenco sono quasi la stessa immagine: a 1920 px la vista 2 è la tabella spostata di 143-182 px, la vista 3 aggiunge un riquadro di 140 × 36 px. Su 432 finestre sintetiche con barra (18 schermate, 24 barre disegnate) la vista era sbagliata in 132: in 76 la vista 3 era salvata come 2, in 5 la risposta era «Gestione Fidi», sempre con la barra scura. In F11 la barra non c’è. Le misure non contengono il bordo rosso della cattura: il suo ruolo resta da isolare.

**Correzione** ([ADR 0050](adr/0050-vista-gestione-fidi-letta-dal-testo.md)). Il router legge la pagina sotto la barra quando ne trova il bordo, senza conoscere il programma che la disegna. La vista dell’Elenco non viene più dalla testa: la nomina il lettore dal testo, come per Gestione Fidi. Il tooltip «Origination BSTORE» è la vista 3. L’intestazione con `N°` o `Tipo` è la vista 1, senza è la vista 2. Sulle stesse 432 finestre la pagina è ora Elenco in tutte e la regola nomina la vista giusta in tutte le 18 schermate.

**Seguito** ([ADR 0050](adr/0050-vista-gestione-fidi-letta-dal-testo.md)). Anche la pagina di uno scatto automatico viene dal testo: l’applicativo, la pagina e la fase sono riconosciuti dalle scritte che la schermata mostra, dichiarate come dati nel catalogo del processo. Nelle 204 finestre sintetiche con pannelli e cornici, chiare e scure, la pagina letta dal testo è giusta in tutte. Fino alla 0071 lo scatto partiva quando il router riconosceva una pagina. Il router sa anche nominare lo schermo intero in una sola passata di DINOv3, dagli esempi più vicini, senza ritagliare la finestra ([ADR 0071](adr/0071-la-testa-decide-lo-scatto.md)): per ora la risposta è solo scritta nel log (`screen_monitor.shows`) e non cambia lo scatto. Il pacchetto porta il file di esempi della prova, 826 schermate, in sola osservazione. Dalla stessa passata una testa addestrata sulle patch dice se lo schermo mostra il processo, quale pagina e dove ([ADR 0071](adr/0071-la-testa-decide-lo-scatto.md)): sui desktop sintetici del lotto 02 nessun estraneo preso per PEF su 1.594 e pagina giusta in 1.410 schermi su 1.440. Per scelta del proprietario del 16 dicembre 2026 questa testa decide lo scatto automatico ([ADR 0071](adr/0071-la-testa-decide-lo-scatto.md)): sullo stesso lotto, col client vero, nessuno dei 150 altri programmi provati è stato acquisito (il router di prima ne acquisiva 85) e la pagina è sbagliata in 2 delle 120 schermate acquisite (il router ne sbagliava 12 su 106); non è ancora misurata su schermi veri (`screen_monitor.decide`).

**16 dicembre · ricorrenza sui dettagli** ([ADR 0001](adr/0001-normalizzazione-inquadratura-frame.md)). La barra interna scambiata per un lato bloccava lo scatto. La testata condivisa favoriva anche lo scambio Note/Fidi. Nei sorgenti si controllano bordi sottili concordi e selezione visibile del dettaglio. Regressioni in `test_window_finder.py` e `test_bper_capture_framing.py`. Restano casi parziali su desktop piccoli. In serata la finestra affiancata accanto a un’altra finestra, anche dello stesso programma, si separa al divisore in qualsiasi posizione (stesso test). Pacchetto Windows da verificare.

**Rimedio per l’operatore.** Resta quello di prima per un solo caso: se la tabella mostra insieme `Tipo` e `Creazione`, la lettura è la vista 1 e la vista 2 va presa con **Acquisisci ora** scegliendo «Risultato ricerca - Colonne estese» ([guida](navigazione-edge.md#se-una-lettura-non-compare-nella-pratica)).

- **Lezione** — Le [misure del router per dimensione](../tests/test_dinov3_router.py) aggregano più pagine e usano la pagina senza barra: la finestra che ospita la pagina non era nel controllo. Controllare ogni variante dell’Elenco a parità di contenuto e dentro più contenitori: barra in alto, pannello laterale, barra di stato, cornice chiara e scura. Il riconoscimento non deve dipendere dal browser, e il processo avrà altri applicativi ([requisito del 15 dicembre](riconoscimento-schermo-intero.md#diagnostica-del-15-dicembre-2026)). Una differenza di pochi pixel fra due viste va letta dal testo ([regola](../tests/test_text_views.py)), non chiesta alla testa. L’indirizzo del browser può conservare il numero della vista precedente.
- **Prova di chiusura** — Mostrare in sequenza elenco iniziale, colonne finali e tooltip Evidenze. Verificare 1 → 2 → 3 su schermata, Coda e copertura dopo il dettaglio con numero leggibile. Incrociare finestra normale, massimizzata e F11 con bordo acceso e spento, tema chiaro e scuro, e con un pannello laterale aperto nel programma che ospita la pagina. Nessuna lettura dell’Elenco deve chiamarsi «Gestione Fidi». Per le misure del modello usare il [corpus HD nativo](../src/training/README.md).
- **Cronologia** — 13 dicembre, `ce961d4`: riprodotto sul client Windows. 15 dicembre: causa riprodotta con emulatore e router distribuito, correzione e test nei sorgenti. Non ancora eseguiti: la suite completa e i test lenti su Modal, la misura della regola sui lotti di controllo e di test, la prova di chiusura sul pacchetto Windows. Rischio residuo: barre chiare, dove il bordo della barra non si trova e la pagina può ancora essere sbagliata; contenitori con un pannello di lato, dove la pagina è sbagliata in 10 finestre sintetiche su 108 e una cornice chiara può far tagliare la pagina (misura e cause nell’ADR 0050); tabella intera, che chiede lo scatto manuale della vista 2. 15 dicembre, seguito: la pagina dello scatto viene dal testo (ADR 0050), con test nei sorgenti e misure nel contenitore di sviluppo; restano il router a decidere quando scattare, la suite su Modal e la prova sul pacchetto Windows.

### EA-05

**Colonne estese mancanti anche dopo lo scatto** · Riprodotto, recupero manuale verificato su una pratica.

Nei giri C e D le colonne fisse coprivano il numero PEF nelle viste 2 e 3. Dopo il dettaglio le letture restavano «Navigazione · nessuna pratica individuata» e la vista 2 obbligatoria restava mancante. Nel giro D il numero e la data erano entrambi leggibili all’80% di zoom. È una condizione di quella prova.

Il [controllo di identità durante EA-11](#prova-delle-note-sul-simulatore) ha rilevato anche una testata tagliata a destra nel dettaglio a 860 × 625. In 10 schermate su 10 il lettore ha lasciato il numero non verificato. Il numero leggibile nella scheda del browser e la presenza dell’NDG non dimostrano quale pratica sia attiva. In questo caso il rifiuto è corretto.

Il 13 dicembre su `d6cd4cd` abbiamo [ispezionato due Note](https://modal.com/apps/alfio-caprino/main/ap-VdjnFRPTy8ejE1KXpdv3qJ) a 1102 × 888 e 1104 × 682. Il giudice del browser le classifica `PARZIALE`. Il bordo destro e il numero PEF nella testata sono coperti. Si vede l’ultima riga. In entrambi i casi il campo conserva tutte le 100 cifre e i 20 caratteri finali del riferimento. Restano rispettivamente due e tre errori di caratteri a spazi rimossi. Qui la classificazione del riquadro da sola non dimostra un troncamento del testo.

Nella [prova con archivio cifrato](https://modal.com/apps/alfio-caprino/main/ap-PZu5Pdmx97mDkOLW9yktlS) il client ha lasciato entrambe le letture senza attribuzione, anche tornando a un dettaglio della stessa pratica con testata intera. Le altre viste erano predisposte con dati sintetici. Per ciascun caso due tentativi di export ordinario e uno di recupero dopo il riavvio hanno prodotto zero file. Mantenere queste finestre tra i casi negativi di [EA-11](#ea-11).

- **Lezione** — Mantenere la [protezione dell’identità](../tests/test_selected_practice_flow.py). Guidare alla riacquisizione con numero visibile. NDG e vicinanza temporale da soli non autorizzano ad attribuire la riga.
- **Prova di chiusura** — Ripetere con numero coperto e poi leggibile, una e più righe, due pratiche dello stesso cliente. Prima la vista deve restare mancante e l’export bloccato. Dopo lo scatto valido e il dettaglio, solo il fascicolo corretto deve ricevere «Creazione» e la copertura della vista 2. Controllare anche la guida e l’Excel a più dimensioni.

## Integrità dei dati e messaggi all’operatore

### EA-19

Nel [confronto dei classificatori P2](../models/pef-beta/lilt-layout-v2/README.md) LiLT poteva annettere alla descrizione breve parole di una garanzia vicina, per esempio GR. o IPOTECA. Il client scarta i frammenti isolati e per la dicitura breve accetta soltanto la riga OCR completa con il fido verificato. Le prove coprono anche la conservazione del testo lungo originale. Nei due casi privi di collegamento il campo rimane vuoto.

**Controllo del collegamento dopo l'addestramento di LiLT, 18 dicembre 2026.** Il controllo sul testo breve `457 - CONSAP DR BIS` richiedeva il fido accanto alla descrizione quando il lettore ricostruiva il tooltip dalle righe OCR. Se LiLT assegnava direttamente il ruolo al testo, bastava invece un solo F1 visibile altrove nella pagina. La [prova con e senza F1 sulla riga della garanzia](../tests/test_text_views.py) riproduce il secondo caso. Ora anche il testo assegnato da LiLT richiede un collegamento univoco. Restano da verificare il consolidamento e il file Excel su Windows.

**Lettura del riferimento del fido, 18 dicembre 2026. Correzione nei sorgenti, verifica Windows aperta.** Sui 37 PNG di [validazione](../data/pef-beta/lilt-layout-v2/README.md) delle viste 5–8 il lettore originario restituiva E trenta volte e lasciava il numero vuoto sette volte. Il pulsante non era annotato nel generatore precedente. Il suo bordo disturbava l'OCR e la sua altezza allargava la fascia delle intestazioni fino alle righe dei dati. A volte la scadenza confluiva nella descrizione, oppure la scadenza della seconda linea veniva letta come data di creazione.

Il generatore verifica il riferimento della prima riga. Il lettore isola il testo del pulsante, ripete l'OCR e separa le colonne in base alle intestazioni. Una lettura incompleta del numero richiede verifica. Per recuperare un tooltip CONSAP DR BIS occorrono il testo esteso letto, la descrizione breve e il numero del fido accanto alla garanzia. Con i filtri del client su Linux si passa da 263 a 356 valori corretti su 361, con F1 corretto in 37 casi su 37. Restano tre errori OCR e due tooltip senza collegamento leggibile. Le [prove della lettura](../tests/test_offline_extraction.py), [delle colonne](../tests/test_training_evaluation.py) e [dei tooltip](../tests/test_text_views.py) coprono anche i casi ambigui. Il [riscontro per campo](../data/pef-beta/lilt-layout-v2/val/client-fidi.json) conserva i cinque scostamenti.

La prova si ferma alla ricostruzione dei campi. Non dimostra uno scambio di garanzie dopo il consolidamento. Verificare [la lettura di F1 e F2](playbook-edge-agent.md#controlli-ripetibili-per-la-beta-pef) nel client e ripetere sullo ZIP Windows prima di chiudere il rischio.

**Il testo esteso di F2 può finire su F1** · P0 · Riprodotto su letture sintetiche il 17 dicembre 2026, base `b5c51cd`. Corretto in `d8decf1`, collaudo Windows aperto.

Con F1 completo e una lettura parziale più sicura di F2 si poteva ottenere l’importo di F1 insieme al testo dell’ipoteca di F2. L’export per NDG poteva anche cambiare il numero di fido. Il consolidamento della pratica proteggeva i sei campi della linea e sceglieva separatamente le descrizioni estese. Nel simulatore l’ordine delle garanzie poteva decidere il testo atteso.

- **Correzione** — Il [consolidamento](../src/edge-agent/practice_consolidation.py) lega i tre testi al fido anche tra sessioni. A video il simulatore verifica il riferimento della garanzia. Con più codici F1/F2 rilevati il lettore omette i testi che non riesce a collegare a una riga univoca. Il caso con riferimenti illeggibili resta da controllare a video.
- **Prova** — [Lettore](../tests/test_text_views.py), [righe tra sessioni](../tests/test_practice_consolidation.py), [file Excel](../tests/test_excel_export.py) e [associazione G2 a F2](../tests/browser/bper_operations.cjs). Nelle nove viste con una lettura aggiuntiva di F2 l’export conserva F1 e il testo di F1.
- **Chiusura** — Ripetere sullo ZIP candidato con numero leggibile, coperto e con due descrizioni uguali. La [scelta della linea prioritaria](../data/processo-mutui/matrice-lacune.csv) resta una questione operativa se entrambi i fidi sono compatibili. Tenere il dato in verifica finché il collegamento è incerto.

### EA-20

**Pannello laterale, 18 dicembre 2026.** Nella [prova su sei pratiche](../models/pef-beta/compact/README.md) entrambe le teste riconoscevano le otto pagine di `compact-pef-03`. Sul monitor 1920 × 1200 il colore comune del pannello e della barra inferiore nascondeva l’angolo. La testata a basso contrasto spostava il bordo alto da 78 a 157 px. Dopo lo scarto ordinario il [localizzatore](../src/edge-agent/window_finder.py) segue il divisore fino alla barra superiore. Il rettangolo (185, 78, 1920, 1164) include la testata. Le otto pagine entrano in coda con entrambe le teste. I [test](../tests/test_window_finder.py) coprono pannelli a sinistra e a destra, un vicino largo, una copertura e un riquadro già intero. Il [protocollo](playbook-edge-agent.md#controlli-ripetibili-per-la-beta-pef) separa il recupero geometrico dalla seconda lettura sperimentale delle finestre piccole. Rimane il collaudo Windows.

**Controllo dei falsi scatti.** Nella prima ripetizione sulle [nove pratiche di prova](../data/pef-beta/preserve-probe/manifest.jsonl) il recupero del pannello consentiva anche due scatti su Elenco con menu e senza risultati. La candidata aggiungeva uno scatto su un altro Elenco vuoto. Il pannello scuro bloccava otto pagine. La [decisione 0078](adr/0078-verifica-cattura-pef.md) documenta il controllo dei bordi coincidenti e le esclusioni visive. Le prove successive hanno isolato anche una denominazione troncata confusa con una completa e un’icona che prolungava il divisore oltre la barra inferiore. I test ora distinguono la vista iniziale dalla vista con la data e verificano l’interruzione del bordo prima dell’icona. Provare entrambe le posizioni della tabella con dati e i menu da due e sei azioni. La [verifica per fotogramma](../models/pef-beta/compact/README.md#conservazione-delle-finestre-medie-e-grandi) confronta anche i ritagli validi di partenza.

**Aggiornamento del 17 dicembre 2026.** Il confronto sui medesimi fotogrammi ha isolato due cause ulteriori. Una barra interna poteva vincere sui bordi del desktop e la somiglianza del colore al centro variava spostando la stima di una patch. La [decisione 0078](adr/0078-verifica-cattura-pef.md) definisce l’inquadratura e il confronto per singolo scatto. La chiusura richiede la prova sul dispositivo Windows e sulla sessione remota degli operatori.

Su due schermate il rettangolo esterno della sessione certificava anche la pagina interna tagliata. La correzione `bd19662` tratta una sessione a schermo intero come il monitor. La verifica comprende il test `test_fullscreen_session_does_not_certify_an_inner_window_as_complete` e dodici fotogrammi aggiuntivi su quattro pratiche. Nel client le quattro pagine intere passano, le otto coperte o tagliate vengono fermate.

**Falsi tagli sulle tabelle e due finestre riunite in un solo riquadro** · Riprodotti il 17 dicembre 2026 con il client Linux su monitor sintetici. Correzione nei sorgenti, verifica Windows aperta.

Su Gestione Fidi massimizzata il bordo della tabella poteva sembrare il limite della finestra. Su desktop-004458 un tratto di un’icona separata dal bordo sembrava una copertura. Due finestre sfalsate potevano invece chiudere insieme un rettangolo apparentemente integro. La prima correzione per le tabelle da sola lasciava passare tre sovrapposizioni.

Il [localizzatore](../src/edge-agent/window_finder.py) recupera l’area massimizzata soltanto se testata, barra, estensione e bordi concordano. Per una linea corta che sembra proseguire oltre l’angolo verifica anche lo spazio verso il bordo. Per due finestre sfalsate controlla i lati, la testata e il fondo della finestra davanti. Le [regressioni](../tests/test_window_finder.py) coprono entrambi i lati e il caso dell’icona contigua o separata.

**Prova sullo stesso insieme di 256 immagini.** Le finestre libere restano a 123/128 (10/10 sotto 1.400 px, 58/59 da 1.400 a 1.999 px, 55/59 da 2.000 a 2.799 px). Le massimizzate passano da 108/128 a 122/128 (da 63/69 a 67/69 e da 45/59 a 55/59 nelle ultime due fasce). Totale da 231 a 245. Nessun esempio in questo insieme a 1912 × 1012 o da 2.800 px in su.

**Prova sulle 320 aggiunte** a parità di pesi. Il client legge il monitor intero senza indicazioni di finestra dal sistema. Le prime due righe contano le pagine corrette sul totale atteso. Le ultime due contano i rifiuti corretti su 30 monitor di addestramento separati. Le fasce si riferiscono alla larghezza della finestra.

| Finestra | 1912 × 1012 | < 1.400 | 1.400–1.999 | 2.000–2.799 | ≥ 2.800 | Totale |
|---|---:|---:|---:|---:|---:|---:|
| Libera | — | 13/13 | 73/75 | 68/73 | — | 154/161 |
| Massimizzata | — | — | 85/87 | 67/72 | — | 152/159 |
| Coperta | — | 5/5 | 3/3 | 2/2 | — | 10/10 |
| Fuori monitor | — | 13/13 | 6/6 | 1/1 | — | 20/20 |

Il client ha riconosciuto **306/320** pagine, senza assegnazioni errate. Nove riquadri discordano con la testa e cinque pagine sono classificate fuori processo. Per le 306 decisioni positive il ritaglio comprende i riquadri dei campi nominati. Nel contenitore browser risultano 111/113 pagine corrette con tema chiaro e 100/105 con tema scuro. Nella cornice applicativa sono 43/47 e 52/55. Tenere invariati i controlli sulla visibilità e sulla concordanza. Ripetere su casi indipendenti e sullo ZIP candidato.

### EA-21

**Note a Istruttoria ammessa come Fidi o Note da Richiesta** · Riprodotta in cinque disposizioni fisse il 17 dicembre 2026. Correzione nei sorgenti, collaudo Windows aperto.

Con zoom al 100% la testa selezionava Fidi in tre casi e Note da Richiesta in due. Il lettore visivo della scheda attiva restituiva lo stesso esito per la scheda centrale e per una scheda illeggibile. La [prova del worker](../tests/test_bper_capture_framing.py) ha riprodotto quattro invii erronei in coda con la pagina errata suggerita dalla testa. A valle, OCRia e il [filtro sul testo](../src/edge-agent/offline_extraction.py) hanno respinto le cinque schermate e ammesso i tre controlli positivi. Questa prova si ferma prima di LiLT.

Il [controllo della scheda](../src/edge-agent/header_signature.py) distingue ora l’evidenziazione centrale dalle due schede ammesse anche quando la barra va a capo. Il [worker](../src/edge-agent/workers/capture/bper_capture_worker.py) si astiene prima dell’invio. Una scheda illeggibile resta un caso indeterminato. Rimane il controllo OCR.

**Layout operatore.** Chromium ha reso a dimensione nativa la pratica sintetica `schermo-145`, con cornice browser simulata, tema chiaro, seme 11, pannello superiore di 27 px e zoom al 100%. Per ogni layout sono state lette p1–p9 e la nota espansa. I quattro negativi sono Home, Ricerca, Note a Istruttoria e le note per ruolo di Q-Task, usate come distrattore. Il client ha valutato le immagini del monitor con il modello installato, senza rettangolo fornito dal sistema.

In una seconda prova il client ha mantenuto la memoria della finestra tra le pagine di ogni layout, leggendo due volte ciascuna immagine. Anche passando da Fidi a Note a Istruttoria e poi a Note da Richiesta, le decisioni sono rimaste le stesse. I conteggi della tabella si riferiscono a un singolo giro.

| Finestra | Monitor | Pagine corrette | Rifiuti corretti |
|---|---|---:|---:|
| 1912 × 1012 | 1920 × 1080 | 10/10 | 4/4 |
| 1912 × 1030 sotto il pannello | 1920 × 1080 | 10/10 | 4/4 |
| 1280 × 1025 libera | 1920 × 1080 | 10/10 | 4/4 |
| 1920 × 1053 massimizzata | 1920 × 1080 | 10/10 | 4/4 |
| 3840 × 2133 massimizzata | 3840 × 2160 | 10/10 | 4/4 |

A zoom 90% con cornici e temi variabili risultano 10/10 in ciascuna delle quattro disposizioni Full HD e 7/10 in 4K. In 4K il client ha escluso Soggetti e Descrizione fido e ha rilevato un disaccordo sul riquadro della garanzia CONSAP. Le due prove differiscono anche per cornice e tema. Non si può attribuire la differenza al solo zoom.

Sono misure di sviluppo della decisione di cattura su una singola pratica. Le immagini aggiuntive per le dimensioni fisse restano fuori dal corpus. Il collaudo deve verificare l’intera sequenza con le soste reali, il blocco pratica, la coda e l’Excel sul dispositivo Windows.

### EA-11

**Nota troncata accettata come completa** · Bloccante, sorgenti corretti in `787b50a`. Collaudo sullo ZIP in sospeso.

Nel giro D la versione v1 di `sim-005` conteneva 70 caratteri su 818. Il [pannello compresso](../bper-emulator/site/detail.css) mostrava due righe. Il [controllo dei campi obbligatori](../src/edge-agent/screen_workflow.py) rileva valori assenti, quindi il testo parziale soddisfaceva il requisito. Nel giro E, a pannello espanso, v2 conteneva 794 caratteri con lettere e cifre nella sequenza attesa. Restavano differenze di spaziatura e punteggiatura.

- **Lezione** — Un valore presente può essere solo l’anteprima. I [test di copertura](../tests/test_practice_coverage.py) distinguono una nota segnalata come mancante da una lettura completa. Qui il dato si perde prima di quella decisione. Controllare anche la porzione visibile al momento dello scatto.
- **Correzione** — Il [lettore](../src/edge-agent/offline_extraction.py) trattiene il testo se manca il bordo inferiore o il pannello mostra una possibile anteprima. La guida chiede di espandere la nota. La regola e i limiti sono nell’[ADR 0064](adr/0064-doppia-lettura-nota.md).
- **Prova di chiusura** — A parità di pratica e altre viste complete, confrontare anteprima ed espansione. Senza decisioni manuali, una nota parziale deve restare da verificare e bloccare l’export della pratica, sia dalla [GUI](../tests/test_workbook_export_coverage.py) sia dal [recupero](../tests/test_practice_export.py). Una nota breve interamente visibile deve passare. Provare anche un testo più alto della finestra. Verificare in Excel inizio, fine, separatori, numeri e segni. La sola lunghezza non basta.

### EA-13

**Nota breve visibile ma campo vuoto** · Riprodotto il 13 dicembre 2026 su `f877374` durante le prove di EA-11. Sorgenti corretti in `787b50a`, collaudo sullo ZIP in sospeso.

Su Modal, a parità di vista 9, l’OCR leggeva le parole della nota sintetica breve. Il campo dopo la classificazione LiLT rimaneva vuoto in 3 dimensioni su 6 con una riga di testo, sia a pannello chiuso sia a pannello aperto. Con due righe a pannello chiuso era vuoto in 6 casi su 6. Il campo mancante richiede una verifica e può bloccare la pratica.

- **Lezione** — Verificare separatamente il testo che l’OCR ha visto, il campo prodotto dal lettore e la completezza del riquadro. Un limite minimo di caratteri penalizzerebbe proprio le note brevi.
- **Correzione** — Se LiLT perde del testo, il lettore recupera le righe OCR dentro il corpo verificato. I [test del lettore](../tests/test_offline_extraction.py) coprono anche un bordo di due pixel e uno spazio spurio nel titolo. La prima versione del controllo scambiava il bordo dell’autore per la fine del testo e pretendeva un titolo senza errori.
- **Prova di chiusura** — Acquisire una nota intera di una riga e una di due righe espansa. Confrontare il testo, escludendo titolo, autore e pulsanti. Verificare anche la nota davvero vuota e la stessa quantità di testo con il seguito nascosto.

### EA-14

**Caratteri errati in una nota interamente visibile** · P0 aperto. Prima riproduzione il 13 dicembre 2026 con `787b50a`. Protezione sulle discordanze numeriche nei sorgenti.

#### Doppia lettura nel client

Il 13 dicembre `78adec9` ha introdotto l’avviso in Coda e il blocco dell’export. `0f6d627` ha collegato gli scatti automatici e manuali alle due letture offline. Il [caso sintetico della percentuale](https://modal.com/apps/alfio-caprino/main/ap-55Aoe5A6lhBLEePtVRUr2U) ha mostrato che `12%` e `12` passavano ancora. Da `d6cd4cd` il confronto include percentuali e per mille. I [523 test mirati](https://modal.com/apps/alfio-caprino/main/ap-99XM6LdTbrMuAdOVWYjxZo) includono anche segni, virgole e raggruppamenti di cifre.

Nella [prova con il lettore reale e il client](https://modal.com/apps/alfio-caprino/main/ap-GI9EuxQYsONB1hCCZhxOy3) a 1912 × 1012, la discordanza ha bloccato l’export ordinario e quello di recupero. Le viste diverse da Note erano predisposte con valori sintetici. Dopo la riapertura dello stesso archivio e la riacquisizione a 1920 × 911, la Coda ha segnato la prima lettura come sostituita. Le celle dei due Excel riproducono il testo restituito dal lettore. Rispetto all’originale restano differenze negli spazi.

La [misura sulle 290 note](confronto-ocr-note.md#verifica-del-client-con-doppia-lettura) separa testo restituito e scatti da ripetere. L’[ADR 0064](adr/0064-doppia-lettura-nota.md) descrive i limiti. Un errore condiviso dalle due letture può sfuggire. Mantenere il controllo visivo prima della consegna e ripetere il [collaudo della Coda](playbook-edge-agent.md#se-la-coda-chiede-di-verificare-cifre-e-segni) sul nuovo ZIP.

#### Riscontro iniziale

**P0 consigliato.** Nel [controllo HD a 1912 × 1012](https://modal.com/apps/alfio-caprino/main/ap-zjuSEBjgNJTW2BpF7cC0pC) su `baa0eec`, una delle 14 note complete ha una cifra in meno già all’uscita di OCRia-nano. La differenza arriva al campo restituito dal lettore offline. Il controllo riguarda dati sintetici. Prima della consegna verificare anche importi, codici, segni e separatori sul testo originale.

Il [riscontro storico](https://modal.com/apps/alfio-caprino/main/ap-8Qr2cprBEWWBtXgCFPljSl) con il lettore di `65cbff4` riproduce 20 esiti corretti su 29 per `note_della_richiesta`. Le 15 pagine «Note a Istruttoria» valgono altrettanti campi correttamente vuoti. Sulle 14 note complete di controllo il risultato passa da 5 a 7 con il lettore di `baa0eec`, secondo `training.evaluation.classify_value`. Ignorando tutti gli spazi e preservando maiuscole e punteggiatura, il lettore di `baa0eec` riproduce 10 testi su 14. Tenere separate le due metriche.

Nella [prova sul simulatore](#prova-delle-note-sul-simulatore) tutte le cinque note lunghe visibili hanno conservato la sequenza delle cifre. In quattro casi su cinque mancava una lettera, cambiava una maiuscola o si verificavano entrambi gli errori. Il testo delle 14 righe OCR, tolti gli spazi, coincideva in ogni caso con quello del campo. A 1920 × 1060 la seconda riga di una nota breve conteneva «Secondà» al posto di «Seconda». L’errore era già presente all’uscita dell’OCR.

- **Lezione** — Un pannello interamente visibile e una copia fedele del campo in Excel non garantiscono la correttezza del testo. La lunghezza può restare identica anche quando cambia una lettera. Evitare sostituzioni automatiche basate sugli esempi di una pratica.
- **Prova di chiusura** — Confrontare originale sintetico, righe OCR, campo e cella. Registrare separatamente omissioni, sostituzioni, cifre, segni, separatori e spazi. Ripetere su più pratiche e dimensioni. Per confrontare modelli usare il [corpus HD versionato](../src/training/README.md).

#### Dove cambiano i caratteri

Il 13 dicembre su `6bf43e5` abbiamo [riprodotto dieci schermate](https://modal.com/apps/alfio-caprino/main/ap-sUV1OU190UwEZg7LcRUeDW) della vista 9 nelle cinque dimensioni in cui la nota originale era interamente visibile. Per ogni dimensione abbiamo usato le 14 righe di `sim-005` e la variante sintetica di tre righe del [collaudo](playbook-edge-agent.md#come-collaudare-la-nota). Il riferimento è il testo effettivamente mostrato dal browser, suddiviso per riga. Le 85 letture riguardano due soli testi.

La [traccia del lettore](https://modal.com/apps/alfio-caprino/main/ap-b0EXnT4iWqlR5saAyJkn9i) riproduce le stesse sei righe errate. Escludendo gli spazi, le altre 79 coincidono. In queste dieci schermate non si osservano differenze di cifre o punteggiatura. Gli spazi differiscono anche in righe altrimenti corrette.

| Testo atteso | Lettura | Larghezza della finestra e riga |
|---|---|---|
| immobile | immoile | 1280 px, riga 4. 1366 e 1920 px, riga 10 |
| corso | corsO | 1920 e 2560 px, riga 14 |
| Seconda | Secondà | 1920 px, riga 2 della nota breve |

Con il riconoscitore OCRia-nano `h-x1.5-w1-s0`, i codici emessi da `rec_latin.onnx` già omettono la «b» o indicano «O» e «à». Una seconda decodifica CTC che raggruppa le ripetizioni e rimuove i vuoti restituisce lo stesso testo del client su 85 righe. Anche leggendo oltre la larghezza utile non si recuperano i caratteri. Il campo dopo LiLT conserva la sequenza delle righe, ignorando gli spazi. Le sei righe errate hanno punteggi medi tra 0,970 e 0,983. La media comprende anche i passi privi di caratteri e non certifica la singola lettera.

Il [confronto a parità di riconoscitore](https://modal.com/apps/alfio-caprino/main/ap-FcpZvWgInHgoO73MO4MLEi) ripete ogni riga singolarmente, mantenendo la larghezza di riempimento usata nel gruppo originale. Con lo stesso input tutte le 85 righe hanno restituito il testo della prima prova. I conteggi seguenti includono la punteggiatura e ignorano gli spazi.

| Variante rispetto al client | Righe recuperate sulle 6 errate | Nuovi errori sulle 79 corrette | Righe errate su 85 |
|---|---:|---:|---:|
| Ritaglio spostato di 1 pixel in basso | 5 | 3 | 4 |
| Ritaglio spostato di 1 pixel in alto | 3 | 3 | 6 |
| Stesso ritaglio senza aumento della nitidezza | 4 | 3 | 5 |
| Stesso ritaglio senza regolazione del contrasto | 1 | 2 | 7 |
| Riquadri riportati sull’immagine originale | 5 | 0 | 1 |

Nell’ultima prova abbiamo mantenuto il rilevamento sul fotogramma trattato e riportato le coordinate su quello originale, arrotondandole e aggiungendo due pixel di margine per lato. Abbiamo conservato la preparazione della singola riga a 32 pixel. Questa prova cambia insieme scala, filtri e margine effettivo. Resta «corsO» a 2560 × 1160. Contando anche gli spazi, le righe diverse dall’originale passano da 32 a 26.

**Conclusione sulle 85 righe** — Il riconoscitore produce gli errori e risente del ritaglio e del trattamento dell’immagine. I dati non isolano un unico responsabile fra questi fattori. I [166 test del lettore e dell’export](https://modal.com/apps/alfio-caprino/main/ap-s4MHhBJbgKzMvtLwznrc94) sono passati durante la diagnosi. EA-14 resta aperto.

#### Cifre nel campo restituito

Il [controllo a 1912 × 1012](https://modal.com/apps/alfio-caprino/main/ap-zjuSEBjgNJTW2BpF7cC0pC) e le [altre dimensioni](https://modal.com/apps/alfio-caprino/main/ap-JyHSCheU2QKfP8oBkEFUsF) coprono 211 schermate con nota completa di 14 pratiche sintetiche. Con `baa0eec`, il campo contiene testo in 193 casi. In tutti e 193 coincide con le righe OCR, tolti gli spazi. In 4 casi su 193, su tre pratiche distinte, la sequenza delle cifre è diversa dall’originale. Le altre 18 schermate restituiscono un campo vuoto. La prova si ferma al lettore offline.

| Finestra in pixel | Cifre in meno nel campo | Differenze di caratteri, spazi esclusi |
|---|---:|---:|
| 1912 × 1012 | 1 | 3 |
| 3357 × 1816 | 7 | 24 |
| 3406 × 1944 | 6 | 40 |
| 3619 × 1410 | 10 | 231 |

Il conteggio delle cifre in meno è la differenza di lunghezza fra le due sequenze. Può coesistere con sostituzioni. Le ultime tre schermate ricadono anche in [EA-16](#ea-16).

#### Confronto con RapidOCR

Il [confronto dei lettori](confronto-ocr-note.md) sconsiglia di sostituire direttamente OCRia-nano. Nella [prova con rilevamento comune e margini adattati](confronto-ocr-note.md#prova-esplorativa-con-rilevamento-comune) su 290 schermate di 14 pratiche, Nano sui pixel originali sbaglia la sequenza di cifre in una nota, RapidOCR Small in 13 con un pixel di margine e Medium in 39 senza margine. A 2845 × 1966 Nano sull’originale restituisce una cifra in più. Verificare anche questo caso prima di adottare il trattamento alternativo.

### EA-16

**Righe perse o nota vuota su finestre larghe** · Prima riproduzione il 13 dicembre 2026 con `baa0eec`. Correzione in `0f6d627`, collaudo Windows aperto.

Per la sola vista Note il rilevatore usa il limite di 4096 quando la finestra originale è larga almeno 2800 pixel. Il [collaudo sui sorgenti](confronto-ocr-note.md#verifica-del-client-con-doppia-lettura) comprende le finestre larghe e le altre dimensioni. Ripetere la prova anche passando da una finestra larga a una piccola nello stesso processo.

Il 14 dicembre 2026 la [prova con il processo di lettura](https://modal.com/apps/alfio-caprino/main/ap-tP2Lz4JMpFb7vMqklpUUCf) ha eseguito cinque estrazioni sulla stessa pratica sintetica in ordine. Nota a 1912 × 1012, Elenco Soggetti, Nota a 3840 × 2025, Elenco Soggetti e recupero della prima Nota dall’immagine salvata. Il processo è rimasto lo stesso. Il numero PEF era corretto in tutti e cinque i casi. La nota larga aveva testo. La prima e l’ultima lettura hanno segnalato la stessa discordanza numerica lasciando il campo vuoto. I 45 campi di Elenco Soggetti sono rimasti identici.

Su 26 schermate larghe almeno 2800 pixel con nota interamente visibile, il lettore lascia 18 campi vuoti. Degli 8 compilati, 3 hanno una sequenza di cifre errata. A 3840 × 2025 tutte le 14 note restano vuote. Il rilevatore trova nel corpo di queste note 75 riquadri in totale, contro 173 sulle stesse pratiche a 1912 × 1012. In due schermate a 3840 × 2025 manca ogni riquadro nel corpo. Il limite di 2800 pixel distingue le fasce del corpus, senza indicare una soglia di funzionamento.

La [prova su 40 schermate](https://modal.com/apps/alfio-caprino/main/ap-bgiKCnZSQFuhYRFr7D6hZ5) modifica soltanto il lato massimo di ingresso di RapidOCR prima del rilevamento (`max_side_len`). Nel gruppo delle 26 finestre larghe, il controllo PEF passa sempre. Con il limite di 2000 pixel, in tutti e 18 i casi con campo vuoto il titolo non supera il [controllo del lettore](../src/edge-agent/offline_extraction.py). Portando il limite a 4096 pixel i titoli passano in 26 casi su 26. Il tempo mediano di estrazione completa su queste finestre passa da 2,26 a 3,46 secondi su Modal.

| Finestra | Limite | Righe lette nel corpo | Campi vuoti | Note esatte senza spazi | Campi presenti con cifre errate |
|---|---:|---:|---:|---:|---:|
| 1912 × 1012 · 14 prove | 2000 | 173 | 0 | 10 | 1 |
| 1912 × 1012 · 14 prove | 4096 | 173 | 0 | 2 | 0 |
| 3840 × 2025 · 14 prove | 2000 | 75 | 14 | 0 | 0 |
| 3840 × 2025 · 14 prove | 4096 | 173 | 0 | 3 | 0 |
| Larghezze casuali ≥ 2800 · 12 prove | 2000 | 154 | 4 | 1 | 3 |
| Larghezze casuali ≥ 2800 · 12 prove | 4096 | 166 | 0 | 5 | 0 |

Il limite riguarda l’immagine già preparata. A 1912 × 1012 il client la porta a 2390 × 1265, quindi il limite di 2000 pixel interviene anche nel controllo. Un aumento generalizzato recupera le 18 note vuote, ma peggiora il testo del controllo. Questo risultato ha motivato la scelta in base alla larghezza nativa.

- **Lezione** — Misurare il rilevamento prima del riconoscitore. Un nuovo riconoscitore non riceve i caratteri di una riga priva di ritaglio. Un pannello interamente visibile può comunque restituire testo incompleto.
- **Prova di chiusura** — Ripetere il controllo, le finestre larghe e le altre forme del [corpus HD](../src/training/README.md). Contare riquadri, titoli leggibili, note vuote, note incomplete e cifre errate. Verificare anche PEF, identità della pratica, altre viste, tempo e memoria su una macchina di destinazione. Ripetere la cattura Windows e confrontare il file esportato con l’originale.

### EA-15

**Nota intera scartata per un errore nel titolo** · Riprodotto il 13 dicembre 2026 con `511fe2d`. Sorgenti corretti in `9e46e03`, collaudo sullo ZIP in sospeso.

Su [18 viste native aggiuntive](https://modal.com/apps/alfio-caprino/main/ap-oJc8RDqZ0d3TMf8pyoJH4I) di `sim-005`, Chrome ha mantenuto la stessa area di 1912 × 1012 pixel CSS con tre valori di `deviceScaleFactor` (0,8, 1,25 e 1,5). A 0,8 il [lettore](https://modal.com/apps/alfio-caprino/main/ap-sDK9vC2bXd32voH7bMeX8y) ha letto «Nota della rchiesta». Il campo era vuoto nonostante la presenza di 14 righe leggibili. [Correggendo solo il titolo nella prova](https://modal.com/apps/alfio-caprino/main/ap-8spIePiFyBu0OG0JDvpppt) il controllo ha ritrovato le 14 righe. Le altre densità non presentavano questo scarto.

- **Lezione** — La dimensione della finestra da sola non copre gli effetti della densità di pixel. Il confronto esatto perde un titolo danneggiato, mentre la ricerca per sottostringa accetta anche un titolo più lungo con un significato diverso. I [tre test falliti prima della modifica](https://modal.com/apps/alfio-caprino/main/ap-36LTBrfp29dRIL3GC53Y7g) distinguono i due rischi. Il titolo più lungo è un caso sintetico di controllo.
- **Correzione** — Il [controllo del titolo](../src/edge-agent/offline_extraction.py) ammette un solo errore sull’intera dicitura dopo il riconoscimento di PEF. Nella [ripetizione sulle 78 viste](https://modal.com/apps/alfio-caprino/main/ap-bxtEWP5jauN2RN2pvLwS5f) le prime 60 hanno conservato lo stesso risultato. Le 18 nuove hanno prodotto 9 note e 9 campi vuoti come previsto, comprese le 14 righe recuperate a densità 0,8. Totale di 38 note e 40 campi vuoti. Questo controllo misura la visibilità, mentre [EA-14](#ea-14) rimane aperto per l’esattezza dei caratteri.
- **Prova di chiusura** — Ripetere alle tre densità la nota originale chiusa e aperta, una riga chiusa e aperta, due righe chiuse e il testo oltre la finestra. Verificare che soltanto i tre casi interamente visibili e non ambigui producano testo. Un titolo alterato da solo non deve identificare PEF.

### Prova delle note sul simulatore

Il 13 dicembre su Modal, [Chrome e simulatore](https://modal.com/apps/alfio-caprino/main/ap-v59aDvRqh03VGLQBleobRG) hanno prodotto 36 viste native. Dimensioni di pagina in pixel 1912 × 1012, 1920 × 1060, 1280 × 897, 1366 × 650, 860 × 625 e 2560 × 1160. Per ciascuna, due stati della nota originale di `sim-005` e quattro varianti di sola prova nel browser con testo sintetico di una riga (chiusa e aperta), due righe (chiusa) e 60 righe (aperta).

Il [lettore offline prima della modifica](https://modal.com/apps/alfio-caprino/main/ap-0DgvZV73uqqafTYuZx2aNQ) restituiva testo per 6 anteprime su 6 (da 68 a 72 caratteri) e 4 note fuori finestra su 6. A 860 × 625 restituiva 565 caratteri anche con il pannello espanso ma tagliato. Le altre cinque note originali espanse producevano da 795 a 797 caratteri. Si tratta di un controllo funzionale del lettore dopo il trattamento dell’immagine, distinto dal collaudo del pacchetto Windows e dalle misure dei modelli sul corpus versionato.

Il secondo giro ha aggiunto [24 viste](https://modal.com/apps/alfio-caprino/main/ap-fLYRJ5fVc9DKiPFpK0JxzY) con due righe espanse, tre righe espanse, pannello vuoto e anteprima senza barra di scorrimento. Sul [lettore corretto](https://modal.com/apps/alfio-caprino/main/ap-2vM77bsrmbh8Lkmy7eBCkU) il campo è rimasto vuoto nei 31 casi previsti. Comprendono 12 anteprime, 6 note di due righe chiuse indistinguibili da un’anteprima, 6 note vuote e 7 note tagliate. Le 29 note visibili hanno prodotto testo. Il conteggio riguarda il campo prima dell’attribuzione alla pratica.

| Finestra | Nota originale espansa su 818 caratteri | Note brevi identiche su 4 | Differenza nelle lettere e cifre della nota originale |
|---|---:|---:|---|
| 1912 × 1012 | 796 | 4 | Nessuna |
| 1920 × 1060 | 796 | 3 | Una lettera omessa e una maiuscola |
| 1280 × 897 | 795 | 4 | Una lettera omessa |
| 1366 × 650 | 795 | 4 | Una lettera omessa |
| 860 × 625 | Campo vuoto | 4 | Ultima riga fuori finestra, identità non verificata |
| 2560 × 1160 | 797 | 4 | Una maiuscola |

Nella [prova del client con archivio cifrato](https://modal.com/apps/alfio-caprino/main/ap-uNC5gFC43SGikGRSR6uGwD) le altre viste obbligatorie erano predisposte con dati sintetici. Le note provenivano dal lettore reale. A 1912 × 1012 l’anteprima con e senza barra e il testo oltre la finestra sono rimasti incompleti. In tutti e tre i casi l’export ordinario e quello di recupero hanno rifiutato il file. Dopo la riapertura e lo scatto valido nella stessa sessione, la Coda ha segnato la prima lettura come sostituita. Le sei celle prodotte dai due percorsi coincidevano con il testo del lettore. A 860 × 625 la nota tagliata era anche senza attribuzione ed entrambi gli export erano bloccati.

Le [prime sei regressioni](https://modal.com/apps/alfio-caprino/main/ap-e7jAWn02Gvmz9mhlAzwZI6) sono fallite prima della correzione. Il [test di riavvio e riacquisizione](../tests/test_practice_export.py) riproduce il passaggio dall’anteprima alla cella Excel. Con il [lettore di `4589ceb`](https://modal.com/apps/alfio-caprino/main/ap-SSmP5LxqI6j1k5HnAw50VG) la Coda dava per conclusa l’anteprima. Con il lettore corretto [passano tutti e 405 i test mirati](https://modal.com/apps/alfio-caprino/main/ap-uEhrUgYhmb1aqvBIda0qTN). Il pacchetto Windows riparato del 13 dicembre non contiene queste modifiche.

### EA-09

**Registro attività e Coda discordanti** · Sorgenti corretti in `6eb8f42`.

Nel giro C il registro mostrava «Estrazione completata» e `OK` anche per le letture di navigazione e quelle incomplete. Riportava l’esito tecnico dell’OCR. Dopo l’arresto indicava che il lavoro proseguiva anche a coda vuota.

- **Lezione** — Confrontare lo stesso evento tramite sessione e progressivo. Il [test del registro](../tests/test_capture_tab.py) conserva `OK` nel risultato tecnico e verifica i due esiti operativi nel riepilogo e nel testo esteso. Il [test della guida](../tests/test_capture_navigation_ui.py) controlla le indicazioni dopo l’arresto.
- **Prova di chiusura** — Provare una riga di sola navigazione, una incompleta e una registrata. Confrontare registro aperto e chiuso con la Coda al momento dell’esito. Includere due sessioni con lo stesso progressivo, risposte tardive e arresto con e senza lavoro residuo.

### EA-10

**Tooltip Fidi visibile ma senza valore applicabile** · Differenza fra profili, gestione da verificare.

Nel giro C la vista 6 di `demo` è risultata incompleta in finestra e in F11. Il profilo ha un popup ma dichiara `tooltipField = null`. In `sim-005` il campo era previsto ed è stato letto.

- **Lezione** — Una [vista facoltativa](../src/edge-agent/assets/workflow.json) può richiedere un campo quando viene acquisita. I [test sul testo dei tooltip](../tests/test_text_views.py) distinguono i tipi di vista. Controllare a parte se quel prodotto ha un valore applicabile.
- **Prova di chiusura** — Ripetere la vista 6 con i due profili. Verificare che il caso senza valore sia distinguibile da un campo atteso ma perso e che il tooltip di un altro prodotto non venga usato per riempirlo. Per `sim-005` controllare il valore sul fido giusto in Excel.

### EA-12

**Copertura delle 45 colonne** · Verifica parziale.

Il 17 dicembre, per la beta, sono state allineate la lettura del Tipo BMB in p1 e quella di Filiale relazione in p4. Le [32 chiavi PEF](../data/processo-mutui/riscontri-pef-beta.csv) dispongono di esempi sintetici positivi. Il [test di export](../tests/test_excel_export.py) legge i valori dal file salvato. Restano da misurare OCR e LiLT sul pacchetto e su nuovi casi indipendenti.

In v1 e v2 di `sim-005` mancavano 15 valori rispetto alla pratica intera. Il tooltip Tipo e i 13 campi di Scheda Privati non erano stati mostrati. Il tooltip Evidenze era stato aperto, ma la vista era rimasta in navigazione. La [Scheda Privati](../processes/README.md) appartiene a un altro applicativo e resta fuori dalle nove viste PEF del processo provato.

- **Lezione** — I [test dei metadati](../tests/test_page_metadata.py) verificano la pagina di origine. Per ogni vuoto distinguere campo non applicabile, mai mostrato, non attribuito o perso durante la lettura o l’export.
- **Prova di chiusura** — Aprire separatamente Tipo ed Evidenze con il numero in vista. Seguire entrambi i valori fino all’Excel. Verificare il supporto di Scheda Privati nel processo installato prima di misurarne i 13 campi. Rendere conto di tutte le 45 colonne rispetto ai [valori della pratica sintetica](../bper-emulator/bper_simulator_truth.py), comprese quelle fuori dal percorso provato.

## Altri problemi da affrontare

### EA-06

**Attesa alla prima lettura** · Riprodotto, causa aperta.

Dall’ingresso in coda al primo esito sono passati 59 s in A, 71 s in B e 85 s in C. In C il lettore segnalava 12,1 s. Con limiti temporanei ai thread si sono osservati 26 s in D e 23 s in E. Sono cambiati anche pratica, ordine e stato delle cache.

- **Lezione** — Misurare l’attesa percepita dall’operatore. I [test della Coda](../tests/test_edge_work_queue.py) verificano attesa, errori e recupero dopo un timeout. Per attribuire un effetto ai thread occorre variare solo quel parametro.
- **Prova di chiusura** — Ripetere lo stesso primo scatto sulla stessa macchina a freddo e a caldo. Separare avvio, caricamento modelli, coda, inferenza e pubblicazione. Confrontare con la stessa sequenza prima della modifica. Verificare che siano distinguibili preparazione, attesa e arresto.

### EA-07

**Errore al secondo avvio** · Sorgenti corretti in `f836628`.

Alle 16:18:42 il log riporta `RuntimeError: wrapped C/C++ object of type QLocalSocket has been deleted` in [single_instance.py](../src/edge-agent/single_instance.py). Il dialogo operatore poteva far eliminare la connessione prima dell’ultima chiamata. Il primo episodio di zero scatti precede il rilancio.

- **Lezione** — Terminare lo scambio fra istanze prima di aprire un dialogo modale. Il [test del secondo avvio](../tests/test_daemon_services.py) richiede sia la risposta sia la disconnessione mentre il dialogo è ancora aperto.
- **Prova di chiusura** — Con il pacchetto Windows avviare due volte la stessa copia di prova sullo stesso archivio sintetico. Lasciare aperto il dialogo mentre il secondo processo si chiude. Provare conferma e annullamento. Verificare una sola istanza, una richiesta operatore per rilancio e nessuna eccezione.

### EA-08

**Avvisi oltre il limite di 512 token** · Effetto sui dati da accertare.

Osservati 727, 517 e 572 token. Il [lettore](../src/training/model.py) divide la sequenza prima dell’inferenza. Nessuna prova lega gli avvisi alla nota troncata di EA-11, che corrispondeva all’anteprima visibile.

L’avviso è ricomparso nel [controllo del lettore](https://modal.com/apps/alfio-caprino/main/ap-WPwdCRwQJoVzczFkT6XqGu), anche con 1001 token, e nella [sequenza di cinque viste](#ea-16) con 526. Entrambe le prove sono arrivate in fondo. Per stabilire l’effetto sul testo occorre ancora isolare il passaggio fra le porzioni.

- **Lezione** — Distinguere il conteggio iniziale dalle porzioni effettivamente inviate al modello. I [test di suddivisione](../tests/test_training_model.py) controllano la conservazione delle parole di una riga lunga con una finestra ridotta.
- **Prova di chiusura** — Usare testo sintetico interamente visibile con parole riconoscibili ai lati di un confine tra porzioni. Controllare dimensione di ciascuna porzione, ordine delle parole, assenze o duplicati e valore finale rispetto all’atteso. Registrare anche l’esito se l’avviso si rivela innocuo.

### EA-17

**Un semaforo resta allocato dopo la chiusura del lettore su Linux** · Riprodotto il 14 dicembre 2026 su Modal, Python 3.13, sorgenti di `1b167bb`. Impatto su Windows da accertare.

Al termine della [sequenza di EA-16](#ea-16), `multiprocessing.resource_tracker` ha segnalato un semaforo da ripulire. La [prova con il solo Elenco Soggetti](https://modal.com/apps/alfio-caprino/main/ap-rsUU1qP0gPvuHzjrLsVcFo) riproduce lo stesso avviso. Il fenomeno si presenta anche senza la doppia lettura. Non sono state osservate perdite di risultati.

Con tre avvii del lettore nello stesso processo principale, una lettura reale per avvio e chiusura a lavoro finito, [la chiusura attuale](https://modal.com/apps/alfio-caprino/main/ap-AU7SAj7ixAUp21KBno8UMV) lascia rispettivamente 1, 2 e 3 nuovi semafori in `/dev/shm`. I processi figli sono tutti terminati. Il [servizio](../src/edge-agent/extraction_service.py) chiama `terminate()` anche se il figlio è inattivo. Nella [controprova](https://modal.com/apps/alfio-caprino/main/ap-cIBo9ZSLkrnwxbIR6OL8JI) chiudere prima i canali inattivi e attendere l’uscita naturale per un massimo di cinque secondi lascia 0, 0 e 0 semafori. La variante è stata provata solo nel collaudo.

- **Lezione** — Misurare separatamente il termine del processo e il rilascio delle risorse. Distinguere l’arresto di un lettore inattivo dal recupero di una lettura bloccata.
- **Prova di chiusura** — Ripetere i tre cicli su Linux e misurare gli handle sul pacchetto Windows. Provare anche un processo bloccato e uno interrotto. Verificare che la finestra si chiuda senza attese indefinite e che il [recupero delle catture](../tests/test_edge_extraction_service.py) conservi posizioni e risultati.

### EA-18

**Il simulatore semplice non salva lo scatto prima del riconoscimento** · Regressione introdotta in `0f6d627`, intercettata e corretta il 14 dicembre 2026.

La [prova estesa](https://modal.com/apps/alfio-caprino/main/ap-wj2pVu6bRQQfAYO301Ytoa) ha trovato due errori in [live_simple.py](../bper-emulator/live_simple.py). Rendere obbligatoria la pagina nella preparazione OCR causava un `TypeError` prima del salvataggio del PNG. Questo percorso di prova conserva uno scatto anche quando il classificatore non riconosce nessuna pagina. Il difetto è distinto dall’assenza di acquisizioni nello ZIP del 13 dicembre.

- **Correzione** — Il chiamante che conosce la pagina richiede esplicitamente la seconda immagine per la sola vista Note. Il simulatore semplice può ancora preparare un’immagine senza sapere che pagina contiene.
- **Prova di chiusura** — I [284 test mirati](https://modal.com/apps/alfio-caprino/main/ap-Dy2D9RYwaXtelOT5qqZvHH) passano senza modifiche alle asserzioni. Includono il salvataggio senza pagina riconosciuta e il controllo che i pixel del desktop restino fuori dallo scatto.

Il 14 dicembre la [suite prima della correzione](https://modal.com/apps/alfio-caprino/main/ap-SnpuqYMmvurKfWR4SKOYNH) ha riprodotto i due errori, con 2767 test superati e 28 saltati. Su `5bb44be` la [suite completa ripetuta su Modal](https://modal.com/apps/alfio-caprino/main/ap-uVnuWG0NmK1sCtFa3QjG34) ha dato **2769 superati, 0 falliti, 28 saltati e 5 avvisi**. Il gruppo principale ha superato 2725 test con copertura del 90% di `src/edge-agent`. I 44 test di `test_dinov3_router.py` sono stati raccolti a parte ed eseguiti in sette gruppi disgiunti. I cinque avvisi riguardano xFormers e i nomi precedenti delle variabili per le chiavi del percorso batch.

I [controlli statici sui 16 file Python modificati](https://modal.com/apps/alfio-caprino/main/ap-764u313XgyJWrEEKnpjwcc) restano da risolvere. Rispetto a `460e0e2` si ritrovano le stesse 191 segnalazioni Ruff e 86 di mypy. Black riformatterebbe tutti e 16 i file. Bandit a livello medio o superiore segnala le stesse due chiamate di caricamento dei modelli, già vincolate ai file locali.

## Come aggiornare il registro

Seguire il [playbook Edge Agent](playbook-edge-agent.md) per localizzare il problema, definire il test di regressione e ripetere il collaudo sul pacchetto Windows.

Alla prima segnalazione cercare il sintomo tra le schede. Per una ricomparsa riaprire lo stesso ID e aggiungere data, versione e controllo che non ha intercettato il difetto. Conservare la prova precedente. Per una causa indipendente usare il primo numero libero successivo al più alto e collegare le schede, come per EA-01 ed EA-02.

Copiare lo schema qui sotto nella sezione pertinente, aggiungere il collegamento nelle priorità e sostituire i segnaposto. Usare solo profili sintetici, passaggi ripetibili e conteggi. Tenere fuori dal repository log integrali, immagini, Excel, nominativi e identificativi reali.

```markdown
### EA-NN

**Sintomo e impatto** · Priorità motivata · Stato · Data e versione della prima osservazione.

Profilo sintetico, ambiente, passi minimi, risultato atteso e osservato.
Causa dimostrata e relativa prova, oppure ipotesi e prova che potrebbe smentirla.
Rimedio temporaneo, limiti e collegamento alla guida, se esiste.

- **Lezione** — Perché il problema è sfuggito, regola da conservare e test che la protegge.
- **Prova di chiusura** — Caso che riproduce il difetto, caso valido da preservare e criterio osservabile.
- **Cronologia** — Data, commit, esito prima/dopo, versione e SHA-256 dello ZIP provato, esito sul client e rischio residuo.
```

Usare **da confermare** per un sospetto, **riprodotto** per un effetto osservabile e **corretto nei sorgenti** dopo la prova di regressione. Una riparazione locale va indicata a parte. Registrare **verificato sul pacchetto** solo dopo la prova di chiusura sulla versione candidata. Per un falso allarme documentare la verifica che lo ha escluso. Conservare la lezione e il controllo anche a problema chiuso.

## Come ripetere il collaudo

Usare l’[emulatore locale](../bper-emulator/README.md), il profilo sintetico `demo` e un archivio di prova separato. Monitor 1 da 1920 × 1200, Edge massimizzato da 1920 × 1160 oppure F11. Il client è offline, con 3 fotogrammi al secondo. Attendere la conferma di ingresso in coda prima di cambiare vista. Il profilo offre le viste 1–6, 8 e 9. «Note a Istruttoria» è fuori catalogo. «Note da Richiesta» è la vista 9.

| Prova | Sequenza e condizioni | Riscontro |
|---|---|---|
| Prima della riparazione | Avvii della cattura alle 15:51 e 16:18. | Entrambe le volte il riconoscimento era disabilitato. Nessuna lettura. |
| A · Bordo attivo | 4 → 5 → 9 → 6 → 8 → 1 → 2 → 3, poi prove di inquadratura e ritorno alla vista base. Una richiesta manuale con «Acquisisci ora». | 13 letture con esito `OK`, incluse le ripetizioni. 9 registrate sulla pratica attesa, 7 viste distinte. La vista base è stata registrata manualmente. |
| B · Bordo disattivato solo nella copia di prova | Vista 1 in finestra massimizzata, poi F11 e 1 → 2 → 3 → 4 → 5 → 6 → 8 → 9. Tutti gli scatti automatici. | 9 letture con esito `OK`, 7 registrate sulla pratica attesa. A schermo intero le tre viste dell’Elenco hanno ricevuto le tre etichette corrette. Il primo scatto massimizzato era ancora etichettato come vista 2. |

Nei primi due giri, **22 letture, 16 registrate e 6 senza registrazione**. Tutte le registrazioni riportavano il numero della pratica sintetica attesa. Il conteggio include le ripetizioni. Lo stato in Coda di quelle sei letture non è stato verificato retroattivamente.

### Ripetizione con verifica della Coda e dei file

Chrome massimizzato sullo stesso monitor. Nelle sole copie di prova, bordo disattivato e filtro titolo `Nuova PEF`. Lo stesso eseguibile riparato ha prodotto gli Excel con `--recovery-export` su un archivio sintetico dedicato. Il percorso tramite dialogo grafico non è stato provato.

| Prova | Sequenza e condizioni | Riscontro |
|---|---|---|
| C · `demo` | 1 → 2 → 3 → 4 → 5 → 6 → 8 → 9. Ripresa con F11 su 4 → 6. | 10 letture, 8 registrate, di cui 2 incomplete sulla vista 6. Le letture 2 e 3 sono rimaste in navigazione. Il tooltip era visibile nella 3, classificata come 2. |
| D · `sim-005` | Viste 1–9 automatiche al 100%. Solo per il processo di prova, `OMP_NUM_THREADS` e `MKL_NUM_THREADS` a 2. | 9 letture, 7 registrate. Tutti i tooltip Fidi e Garanzie risultavano elaborati. La 3 era classificata come 2. Restava obbligatoria la 2. |
| D · Recupero | Al 90% il numero era ancora in parte coperto. All’80% erano leggibili numero e date. Dopo lo scatto automatico della vista base, selezione di «Risultato ricerca - Colonne estese» con «Acquisisci ora», poi vista 4. | 12 letture cumulative, 10 registrate sul PEF corretto, 2 di navigazione, 0 da verificare. Excel v1 prodotto. Il pannello Nota della richiesta era compresso. |
| E · Seconda sessione | Sullo stesso archivio di D, zoom 100%, 4 → 9 con «Nota della richiesta» espansa. Altezza del testo da 32 a 199 px. Limiti ai thread a 4 solo nel processo di prova. | 2 letture su 2 associate alla pratica di D. Excel v2 prodotto con la nota estesa. |

In entrambi i file, controllati il numero PEF, i fogli «Dati Estratti» e «Versioni», i quattro gruppi di intestazioni, le 45 colonne e una sola riga. Rispetto ai [valori attesi](../bper-emulator/bper_simulator_truth.py) della pratica intera, 26 campi coincidono esattamente, 3 sono vuoti in entrambi, 15 sono assenti e 1 differisce. Le prove sono controlli funzionali del client. Non costituiscono un benchmark del modello e non giustificano una dimensione o uno zoom obbligatori.

**Totale dei cinque giri dopo la riparazione** — 46 letture, comprese le ripetizioni, 36 registrate sulla pratica sintetica attesa. Delle altre 10, 4 sono state verificate in Coda come navigazione e 6 non hanno uno stato verificato. Nessuna registrazione su una pratica diversa. La [procedura di recupero](navigazione-edge.md#se-una-lettura-non-compare-nella-pratica) è stata provata con una sola pratica sintetica per archivio.

Controllare la vista visibile prima di confrontarla con l’etichetta del client. Con «Note a Istruttoria» aperta l’indirizzo è rimasto su `#5`. Il [simulatore](../bper-emulator/site/detail.js) mantiene intenzionalmente l’ultima vista di cattura. Nella [Coda](../src/edge-agent/ui/queue_tab.py) distinguere «Navigazione · nessuna pratica individuata» da «Letta · pratica da associare» e «Lettura incompleta · da riacquisire».

## Riparazione e prove di regressione

Nell’installazione mancavano `_C_stable.pyd`, `image_stable.pyd` e cinque DLL. I sette file sono stati ripristinati dalla stessa distribuzione TorchVision 0.29.1 e verificati con gli SHA-256 del suo `RECORD`. Il programma già aperto deve uscire con **Ctrl+Q** e ripartire per ricaricarli. La X può lasciarlo nell’area di notifica.

Lo [spec di PyInstaller](../edge_agent.spec) ora raccoglie i binari di TorchVision. La [creazione dello ZIP](../tools/package_portable.py) controlla l’estensione nativa prima di sostituire l’archivio. Il [worker](../src/edge-agent/workers/capture/bper_capture_worker.py) interrompe la cattura e segnala il mancato avvio del riconoscimento. Copertura nei [test del pacchetto](../tests/test_portable_backup.py) e nei [test della cattura](../tests/test_capture_resilience.py).

| Casi e commit | Prima della correzione su Modal | Dopo la correzione su Modal |
|---|---|---|
| [EA-01](#ea-01) e [EA-02](#ea-02) · `2755cb4` | [Tre fallimenti attesi](https://modal.com/apps/alfio-caprino/main/ap-tWcUwx3htLrYPshLRZtcjl) sul pacchetto incompleto e sul riconoscimento indisponibile. | [233 test mirati superati](https://modal.com/apps/alfio-caprino/main/ap-ucBmp3FtJGhxT5AiqpNt7S). Nella [suite rapida](https://modal.com/apps/alfio-caprino/main/ap-ahEMeJLfv4lID9MFWhyJ2u) 2.669 superati, 28 saltati, 61 esclusi e due avvisi di deprecazione. |
| [EA-07](#ea-07) · `f836628` | [Un fallimento](https://modal.com/apps/alfio-caprino/main/ap-7uEUS3wUnbQsV5GqQ7x9pG). La risposta arrivava, ma la connessione restava aperta per tutta la durata del dialogo. | [50 test di avvio e operatore superati](https://modal.com/apps/alfio-caprino/main/ap-pk1mCpSpusEU3Ou7uZ543V), con copertura del 93% di `single_instance.py`. |
| [EA-09](#ea-09) · `6eb8f42` | [Tre fallimenti](https://modal.com/apps/alfio-caprino/main/ap-OWs5bOMibujwKbFpk3mvg2) nel registro e nella guida. | [185 test mirati superati](https://modal.com/apps/alfio-caprino/main/ap-jx4X8Vb2PtjiVyDFcFwo4z). Il registro usa l’esito di Coda per sessione e numero di cattura. L’esito tecnico dell’OCR rimane nel log diagnostico. |

### Verifiche su Modal del 13 dicembre

| Codice verificato | Esecuzione | Risultato |
|---|---|---|
| Correzione del pacchetto e dell’avvio della cattura, `2755cb4` | [Suite completa](https://modal.com/apps/alfio-caprino/main/ap-E45Yz5QJOA8pSSsgwB0INk) | 2.730 superati, 28 saltati, 5 avvisi. |
| Compresa la correzione del secondo avvio, `f836628` | [Suite rapida](https://modal.com/apps/alfio-caprino/main/ap-DW3gXa6xSmnWAcqZfprTFZ) | 2.670 superati, 28 saltati, 61 esclusi, 2 avvisi. |
| Compresa la correzione dei messaggi, `6eb8f42` | [Suite rapida](https://modal.com/apps/alfio-caprino/main/ap-LAfTcU2qcU10XqEtYkJAJK) e [prove lente mirate](https://modal.com/apps/alfio-caprino/main/ap-UDXhsAZscCrod7wYyPtzo7) | 2.672 superati, 28 saltati, 61 esclusi, 2 avvisi e copertura UI del 91%. Dei 61 lenti, ripetuti i 9 relativi a replay, monitor e finestra tagliata. Passati tutti e 9, con 3 avvisi. |
| Note incomplete e recupero delle righe, `787b50a` | [Suite completa](https://modal.com/apps/alfio-caprino/main/ap-6cMeBMIRcfX95wXDNprRXd) | 2.745 superati, 28 saltati e 5 avvisi in 30 minuti e 31 secondi. Esecuzione precedente al test aggiuntivo di riavvio e alla modifica del titolo di EA-15. |
| Note e riconoscimento del titolo, `9e46e03` | [Test mirati](https://modal.com/apps/alfio-caprino/main/ap-LYiOrF6CwM00W7zrVFs9o2), [suite rapida](https://modal.com/apps/alfio-caprino/main/ap-OaxAImCjrO9gFJ6Ov2twSW) e [prove lente mirate](https://modal.com/apps/alfio-caprino/main/ap-3ShB5S3eidViuShCVIO2cB) | 410 test mirati superati, copertura complessiva del 91% sui due moduli modificati. La suite rapida comprende quei test e ne ha superati 2.690, con 28 saltati, 61 esclusi e 2 avvisi. Dei 61 lenti, superati i 9 su replay, monitor e finestra tagliata, con 3 avvisi. |

Gli avvisi riguardano due variabili d’ambiente in dismissione nei test dei provider e la libreria opzionale xFormers nel replay dell’epoca. Su Windows è stato provato l’eseguibile già presente sul PC con le librerie ripristinate. Le modifiche successive nei sorgenti non sono incluse in quel file.

Per il collaudo delle pratiche seguire il [piano di correzione e collaudo](piano-correzioni-ocr.md) e le [regole di attribuzione](navigazione-edge.md). Conservare qui gli esiti aggregati, senza nominativi, schermate o dati delle pratiche.
