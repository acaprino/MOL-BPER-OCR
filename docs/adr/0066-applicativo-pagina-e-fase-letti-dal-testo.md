# 0066 — Applicativo, pagina e fase letti dal testo

**Stato** · Proposta implementata. Precedenza dello scatto aggiornata dalla 0071  
**Origine** · 15/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0050, 0065

## Motivazione e scelta

Le scritte visibili distinguono Elenco, Gestione Fidi e altre viste nella stessa applicazione. I marcatori dichiarati nel processo permettono di riconoscere una vista anche quando cambia la cornice.

## Conseguenze e limiti

Il testo non autorizza uno scatto automatico rifiutato dalla testa. Le classi di riconoscimento restano distinte da quelle di addestramento. Verificare anche contenitori laterali, desktop e temi scuri.

<a id="adr-0066"></a>

## Riconoscere dal testo l'applicativo, la pagina e la fase di una schermata

La 0071 prevale sulle precedenti regole per scegliere la pagina dello scatto.

- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)

1. **Tre livelli, dichiarati come dati.** Un applicativo, le sue pagine e le sue fasi sono descritti da scritte che la schermata mostra, nel catalogo del processo (`src/edge-agent/assets/workflow.json`, chiave `recognition` di ogni applicativo). Aggiungere un applicativo, per esempio una schermata di terminale, è aggiungere dati: il motore non conosce la PEF.
2. **Il motore** (`src/edge-agent/screen_identity.py`, solo libreria standard) riceve le righe dell'OCR e le regole, e restituisce applicativo, pagina e fase, ciascuno presente solo se il testo lo dice.
   - Una regola elenca scritte che devono esserci tutte (`all`), scritte di cui ne basta un numero minimo (`any`, `min_any`) e scritte che non devono esserci (`none`).
   - Una scritta c'è quando una riga comincia con essa e la scritta finisce a fine parola. Davanti si tollera il segno di un'icona letto come uno o due caratteri («82 Elenco Pratiche X»). Maiuscole, accenti, spazi e i caratteri che l'OCR scambia (l, 1, I; 0, O) non contano.
   - Una scritta di almeno 8 caratteri tollera un errore di lettura («Nota della richicsta»). Una più corta va letta esatta: in quattro lettere «FIDO» non si distingue da «FIDI».
   - Una schermata che due applicativi rivendicano non è di nessuno. Lo stesso vale per due pagine dello stesso applicativo: resta l'applicativo senza pagina.
3. **Applicativo PEF.** Almeno due fra «Gestione Pratiche», «Ricerca Pratica» ed «Elenco Pratiche»: l'intestazione e le schede in alto, presenti in ogni pagina.
4. **Pagine della PEF.** Una regola per ogni pagina che il router nomina; le viste di una pagina restano a `text_views.py` (0050, 0065).
   - Elenco Pratiche: almeno due fra «Filtri Attivi», «Esporta in Excel», «Legenda Icone», «Pratiche in attesa».
   - Elenco Soggetti: almeno tre fra «Ruolo», «Fase di recupero», «Privacy», «Q.A.V».
   - Gestione Fidi e Garanzie: almeno tre fra «FIDI», «GARANZIE», «Totale accordato», «Totale garanzie», «Refresh Rapporti», «Tipo Op.».
   - Note da Richiesta: il titolo del riquadro, «Nota della richiesta». La scheda «Note da Richiesta» non conta: compare anche in Gestione Fidi.
5. **Fase.** La colonna «Navigatore» elenca le fasi e, sotto quelle aperte, i loro passi. La fase di una pagina è l'intestazione sopra il passo della pagina («Elenco Soggetti», «Gestione Fidi e Garanzie»). La colonna è l'insieme delle righe che cominciano dove comincia la sua intestazione, lette dall'alto. Ogni riga prende il nome della fase o del passo noto più vicino; una riga lontana da tutti apre un blocco senza fase, così un'intestazione che il catalogo non conosce non consegna i suoi passi alla fase sopra. Un passo elencato in due blocchi non ha fase. Per una pagina fuori catalogo la fase è l'unica che elenca dei passi. L'intestazione della fase aperta è letta a pezzi sotto il suo segno («lsttor»» per Istruttoria): per questo a una fase basta una somiglianza di 0,6, a un passo serve 0,7.
6. **Il lettore riporta ciò che il testo mostra.** Ogni lettura riuscita porta `_screen` con applicativo, pagina e fase. Non costa un'altra lettura: usa le righe già lette.
7. **La pagina di uno scatto automatico è quella che il testo mostra.** Il router propone la pagina, e serve ancora per decidere quando scattare. Il client la sostituisce con quella del testo quando le due stanno dallo stesso lato della pratica (elenco, oppure pratica aperta). Poi, se la pagina ha più viste, la vista viene dal testo come prima. I campi obbligatori sono quelli della pagina letta.
   - Se il testo non nomina una pagina, lo scatto tiene quella del router, come prima.
   - Se il testo mostra l'altro lato della pratica (catturato come pagina della pratica, il testo mostra l'elenco, o viceversa), nessuno dei due nomi è sicuro: lo scatto tiene il suo nome e va in verifica, come una vista non riconosciuta.
   - Lo scatto manuale tiene la pagina scelta dall'operatore.
8. **Il segnale `view_from_text` accompagna ogni scatto automatico**, non più solo quelli di Elenco e Gestione Fidi. Uno scatto manuale della stessa pagina, mentre quello automatico è in lettura, resta accorpato per Soggetti e Note e accodato per Elenco e Gestione Fidi, come prima.
9. **Ogni scatto di una pagina del catalogo porta l'impronta dei suoi pixel**, prima solo quelli di Elenco e Gestione Fidi. Serve perché uno scatto successivo della stessa immagine sostituisca una lettura rimasta in verifica.

La revisione del processo (`revision`) non cambia: passi, campi attesi e obbligatori sono gli stessi.

### Cosa resta al router

Il router decide ancora quando una schermata è stabile e vale uno scatto, dice da che lato della pratica si è, e dà la pagina quando il testo tace. Finché è il router a far partire lo scatto, una schermata che il router non riconosce non viene letta: il riconoscimento dal vivo, senza l'immagine, è il passo successivo (vedi sotto).

### Alternative scartate

- **Correggere il localizzatore per le cornici che sbaglia** (pannello laterale, cornice chiara). Ogni contenitore nuovo chiederebbe un'altra correzione, e non direbbe nulla su un applicativo diverso dalla PEF. Era la strada su cui il proprietario ha fermato il lavoro.
- **Addestrare la testa con cornici attorno alle pagine.** Servono cornici reali di più programmi catturate in modo nativo, e ogni applicativo nuovo chiede un corpus e un addestramento. Resta possibile per decidere quando scattare, non per dare il nome.
- **Regole scritte nel codice**, come il controllo `is_bper_ocr_screen`. Ogni applicativo sarebbe una modifica al lettore.
- **Riconoscere il programma dal titolo o dal processo della finestra.** Il sistema dice quale programma ospita la schermata, non che cosa mostra: una PEF in un browser e un'altra pagina nello stesso browser hanno lo stesso processo. È il primo dei tre livelli e si aggiunge al testo, non lo sostituisce (vedi sotto).
- **Mandare in verifica ogni scatto di cui il testo non nomina la pagina.** Una pagina Note scorsa oltre il titolo è una lettura buona che il router nomina bene: andrebbe in verifica senza motivo.

### Verifica

Tutte le misure sono fatte nel contenitore di sviluppo, con il lettore del desktop (rilevatore e OCRia-nano, senza LiLT). Non sostituiscono la misura sui lotti di controllo e di test su Modal né la prova sul client Windows, che restano da fare.

- **Emulatore, pagine nude.** 102 schermate: due pratiche sintetiche, le nove viste (una pratica non ha la vista 7), sei dimensioni di finestra da 1280 × 897 a 2560 × 1313. Applicativo 102 su 102, pagina 102 su 102. La fase coincide con quella che il Navigatore dell'emulatore disegna in 66 pagine di pratica su 66 (Soggetti sotto Verifica Preliminare, Gestione Fidi e Note sotto Istruttoria); le 36 dell'Elenco non hanno fase.
- **Emulatore, dentro altre finestre.** 17 pagine (otto viste a 1912 × 1012, nove a 1366 × 768) dentro sei cornici disegnate (barra in alto, pannello a sinistra da 48 e da 280 px, pannello a destra da 360 px, barra di stato, cornice di un applicativo desktop), chiare e scure: 204 finestre. Applicativo, pagina e fase giusti in 204 su 204. Sono le cornici in cui la 0065 misurava la pagina sbagliata dall'immagine.
- **Schermate reali.** 149 schermate delle pratiche di addestramento e di controllo dell'archivio (`data/dataset`), usate come riscontro di fedeltà e non come dati di un modello (ADR 0044). Le 144 della PEF sono riconosciute come PEF, le 5 della Scheda Privati no. La pagina è giusta in 142 e non nominata in 2 (Note scorse oltre il titolo); nessuna è sbagliata. La fase è letta in 88 pagine di pratica su 96: Soggetti 16 volte sotto Verifica Preliminare e una sotto Istruttoria, Gestione Fidi e Note sotto Istruttoria. L'archivio non ha la fase fra i suoi valori: queste letture non sono confrontate con una verità.
- **Altri programmi, disegnati.** Due schermate di terminale (un menu e un'interrogazione anagrafica), con regole scritte come dati nello strumento di misura, sono riconosciute con la loro pagina. Una finestra di Word e un desktop vuoto non sono di nessun applicativo. Sono disegni, non programmi veri.
- **Tempo.** Il riconoscimento su una lettura già fatta costa 23 ms in mediana e 61 al massimo, su 251 letture.
- `tests/test_screen_identity.py`: le quattro pagine; lo stesso risultato con altre righe attorno e i riquadri spostati; la lettera sbagliata; la pagina fuori catalogo; la scheda Note che non è la pagina Note; un altro programma e una lettura vuota; la fase, anche sotto un'altra fase, con l'intestazione letta a pezzi, elencata due volte, sotto un'intestazione sconosciuta e fuori dalla colonna; un secondo applicativo fatto di soli dati; la schermata contesa; la scritta corta e la fine parola; il segno dell'icona; la scritta vietata; le regole rifiutate.
- `tests/test_workflow_state_machine.py`: il catalogo legge le regole, le rifiuta per una pagina che non è un passo, e quello installato ne ha una per pagina.
- `tests/test_offline_extraction.py`: il lettore riporta `_screen`.
- `tests/test_local_extraction_client.py`: lo scatto prende la pagina che il testo mostra, e la vista di quella pagina; la tiene quando il testo tace, è malformato o la lettura fallisce; va in verifica quando il testo mostra l'altro lato; lo scatto manuale tiene la sua; i campi obbligatori sono quelli della pagina letta.
- `tests/test_bper_capture_lifecycle.py`: ogni scatto automatico parte con `view_from_text`, quello manuale no. Il test che fissava Soggetti senza il segnale è sostituito: è la decisione del punto 8.

### Limiti noti

- **Il primo livello non c'è ancora.** Quale programma ospita la schermata (browser, terminale, Word) lo dice il sistema operativo, con processo, titolo e classe della finestra, che il client già legge. Non è ancora usato per il riconoscimento e va provato su Windows.
- **Lo scatto parte ancora dall'immagine.** Vedi «Cosa resta al router».
- **Pagine scorse oltre le loro scritte.** Una pagina Note senza il titolo in vista non è nominata dal testo e tiene il nome del router: 2 schermate reali su 20.
- **Nota letta da uno scatto proposto come altra pagina.** L'immagine originale per le note lunghe (ADR 0064) è conservata solo quando il router propone Note. Se il router propone Gestione Fidi e il testo mostra Note, la nota è letta senza.
- **Fase non verificata su dati reali**, e non letta quando il Navigatore è fuori dalla vista o la sua intestazione aperta è troppo rovinata (8 pagine reali su 96). Oggi è riportata nella lettura e non è usata da nessuna regola.
- **Passi del Navigatore.** L'elenco dei passi viene dalle schermate viste. Un passo sconosciuto sopra quello della pagina lascia la fase vuota.
- **Due controlli sul testo.** `is_bper_ocr_screen` decide ancora se una lettura è fuori dal flusso, con scritte proprie nel codice. Va ricondotto alle regole del catalogo.
- **Regole non misurate sui lotti.** Le scritte sono scelte guardando emulatore e schermate reali di addestramento e controllo. Vanno misurate sul controllo e, una sola volta, sul lotto di test (ADR 0027).
- Le sessioni salvate prima di questa decisione si riaprono come sono. Uno scatto in attesa salvato con il segnale, se riletto, prende la pagina che il testo mostra.

<a id="adr-0050"></a>

## Leggere dal testo la vista di Gestione Fidi

Il riconoscimento testuale si applica alla vista. Per la decisione di scatto vale la 0071.

1. Il router riconosce la pagina. Le sue risposte 5, 6, 7 e 8 valgono tutte Gestione Fidi e Garanzie, e la soglia di stabilità e gli avvisi di salto usano la pagina. Le varianti 1 e 2 dell'Elenco restano risposte del router. Prima il router sceglie la vista con il logit più alto tra le nove e la accetta solo se il suo margine sul logit «altro BPER» supera la soglia della testa e almeno 0,10. Solo dopo una risposta da 5 a 8 diventa Gestione Fidi. Non esiste un punteggio di famiglia.
2. Il lettore offline decide la vista dalle righe OCR del fotogramma (`src/edge-agent/text_views.py`) e legge il tooltip più in alto. Senza tooltip la vista è la 5. Un codice di fido dà la 6, il codice 457 o la parola SOSTEGNI la 7, la parola IPOTECA la 8. Un tooltip di garanzia che non riempie alcun campo, come quello della fideiussione, vale la 5.
3. Il client locale dà al risultato il nome della vista letta prima di salvarlo e pubblicarlo. La mappa del processo, la copertura e l'export seguono quel nome. Lo scatto manuale conserva la vista scelta dall'operatore.
4. Una lettura fallita non ha testo e resta Gestione Fidi e Garanzie. La sostituisce una lettura riuscita della pagina senza popup, non quella di un tooltip.
5. Per ogni cattura in attesa l'archivio di recupero salva se la vista va letta dal testo. Le catture salvate prima di questa versione conservano la vista con cui sono state catturate.
6. Il router legge dall'artefatto il lato d'ingresso, 224 o 448 px, così da poter distribuire la testa a 448 px.
7. Un fotogramma che l'inquadratura lascia com'è (`UNCHANGED`) non va al riconoscimento. Succede quando falliscono tutte e tre le inquadrature. Il sistema non indica alcuna finestra: nessuna soddisfa il filtro del titolo, la finestra è fuori dal monitor o ne mostra meno di 16 px, oppure manca l'API delle finestre. Attorno al contenuto non c'è uno sfondo uniforme. Il localizzatore del router non trova BPER nel monitor. La cattura va in pausa e l'avviso dice che è sospesa finché la finestra non torna. La visita mostrata prima resta com'era: se tornano gli stessi pixel, una vista in attesa o già acquisita non viene acquisita di nuovo. Il salto conta come un fotogramma non riconosciuto: al ritorno, il dettaglio di un'altra pratica apre una nuova selezione (ADR 0048). Lo scatto manuale resta possibile e riprende l'intero monitor. Decisione del responsabile del 5 dicembre 2026.
8. Un fotogramma di un solo colore non va al riconoscimento, come al punto 7: è un monitor vuoto o una pagina in caricamento senza barra del browser. Il criterio è la deviazione standard dei grigi dell'immagine ridotta a 256 px di larghezza, sotto 2. Il router dà la stessa risposta (`SCARTO-vuoto`) quando un'immagine simile gli arriva per altre vie. Prima la testa a 448 px riconosceva un monitor scuro come Elenco Soggetti e una finestra bianca come vista 8.
9. Dentro la finestra indicata dal sistema, il router legge la finestra intera solo se la pagina la riempie: la pagina trovata dal localizzatore tocca i bordi sinistro, destro e inferiore, a meno di 16 px o dell'1 % del lato. Una pagina annidata in un desktop remoto lascia un margine. In questo caso il router legge solo la pagina trovata, e la consegna all'inquadratura anche quando la rifiuta: altrimenti la testa può scambiare l'intero desktop per una pagina. Per non cercare la pagina a ogni fotogramma, il localizzatore ricorda la finestra finché sono uguali la sua dimensione e i pixel sopra la pagina, cioè la barra del browser. Senza barra (schermo intero) cerca la pagina a ogni fotogramma. Una finestra trovata ma rifiutata viene cercata di nuovo appena i suoi pixel cambiano, senza il controllo rapido del rettangolo già trovato. Su un fotogramma di un solo colore il localizzatore non cerca nulla. Lo scatto manuale riprende ciò che riprende la cattura: in un desktop remoto, la finestra trovata anche se rifiutata, non tutto il desktop. Decisione del responsabile del 5 dicembre 2026 («Keep 448 + 2 fixes»).

La stessa regola misura il gruppo di controllo, perché `tools/view_rules.py` la importa: app e misura leggono la stessa regola.

### Alternative scartate

- **Lasciare tutto alla testa del router, con più dimensioni di addestramento.** Sul controllo le fasce casuali migliorano con 1, 2 e 3 dimensioni per pratica, ma i guadagni calano e restano sotto il 97 % (ADR 0049).
- **Ricavare la vista dalla riga della garanzia.** È la regola sbagliata del vecchio emulatore e contraddice la guida.
- **Leggere dal testo anche la variante dell'Elenco.** La regola sulle intestazioni dell'Elenco resta uno strumento di misura. Con la risposta del router per l'Elenco, ogni fascia del controllo supera già il 97 %.

### Verifica

Misure sul gruppo di controllo. La pagina viene dalla testa a 448 px addestrata su `emulator-shapes-train-v1`, la vista di Gestione Fidi dalla regola, la variante dell'Elenco dalla testa. Il riconoscimento della pagina non dipende dalle etichette 7 e 8.

- Ogni forma nominata e ogni fascia casuale arriva almeno al 97 %. La cella più bassa è quella delle proporzioni oltre 1,9, con 137 viste su 141 (97,2 %). Con lo zoom al 90 % le viste corrette sono 129 su 131.
- Il solo riconoscimento della pagina è corretto in 2.124 casi su 2.127, con la cella più bassa al 97,9 %.
- Il risultato è lo stesso con il margine locale a 0,10 e a 0.
- La regola è stata congelata prima di leggere il controllo, nella copia `view_rules.content.frozen.py` di `tools/view_rules.py` (SHA-256 `e8dd35e3…4b8a`). Nomina correttamente 816 viste di Gestione Fidi su 816, valutate con le etichette ricavate dal contenuto.
- Dopo la revisione la regola è passata nell'app (`src/edge-agent/text_views.py`, SHA-256 `bd2e3810…`). È stata verificata il 5 dicembre 2026 sulle righe del lettore del desktop, preparate da `preprocess_for_ocr()`: nomina correttamente 1.173 viste di Gestione Fidi su 1.173, le 816 del controllo di `emulator-shapes-v2` e le 357 di `emulator-shapes-control-random-v1`, con ogni cella al 100 %. Il riconoscimento del tooltip non trova alcuna riga nelle 345 viste senza tooltip e ne trova esattamente una in ognuna delle 828 viste con tooltip. Due errori di lettura non cambiano la vista: 340175 invece di 340176 a 3840 × 2160, e «5OSTEGNI», risolto dal codice 457. Esecuzione: `/recvol/fidi-text-check-v1/20261205T065319`, strumento `tools/fidi_text_check.py`.
- Sul nuovo lotto di controllo con 90 dimensioni casuali (`emulator-shapes-control-random-v1`), la testa scelta riconosce 753 viste su 764, non accetta per errore alcuna pagina e rifiuta 90 Home su 90. Le celle più basse sono le larghezze sotto i 1400 px e quelle tra 1400 e 1999, con 159 viste su 163 ciascuna (97,5 %).
- La testa è stata scelta con una regola fissata prima di ogni misura (SHA-256 `e30635f3…caad`). Una testa riaddestrata con le etichette corrette dà lo stesso risultato sul lotto e sbaglia una vista in più sul pannello di scelta.

Misura unica sul lotto di test (`emulator-shapes-test-random-v1`, 5 dicembre 2026). Il candidato congelato è la testa a 448 px (SHA-256 `79663d6c…`) con la regola `text_views.py` (`bd2e3810…`) e la soglia dell'app, max(soglia della testa, 0,10). Gli hash della testa, della regola, dei sorgenti e delle quattro tabelle sono stati registrati prima della lettura. La stessa procedura, ripetuta prima sul lotto di controllo, ha riprodotto cella per cella le 753 viste su 764. Il gruppo di test di `emulator-shapes-v2` era già stato letto e non conta (ADR 0027).

- Ogni cella supera il 97 %: 724 viste corrette su 733. La cella più bassa è quella delle proporzioni oltre 1,9, con 237 su 241 (98,34 %). Le larghezze vanno dal 98,56 % al 99,28 %.
- Nessuna pagina accettata per errore. Sono state rifiutate tutte le 90 Home, e nessuno dei 90 fotogrammi di Note fuori catalogo è stato accettato. Una sola Note da Richiesta è stata rifiutata (9 → scarto).
- La colonna 1912 × 1012 è corretta in 131 casi su 131.
- Il solo riconoscimento della pagina è corretto in 728 casi su 733, con la cella più bassa al 98,56 %. La testa da sola, sulla vista esatta, arriva a 612 su 733 e resta sotto il 97 % in ogni cella: le viste di Gestione Fidi vanno lette dal testo.
- Errori: 1 → 3 (2), 8 → 5 (2), 2 → 1, 1 → 2, 3 → 1, 4 → 5, 9 → scarto. I due 8 → 5 sono letture «S5-IPOTECA» del codice 55 (vedi i limiti).
- I fotogrammi del lotto sono schermate della pagina alla dimensione della finestra e arrivano alla testa senza passare dall'inquadratura. Il punto 7 riguarda solo i fotogrammi in cui l'app non trova la finestra, e il lotto non ne contiene: il risultato vale anche con il salto. Il passaggio del router del desktop sui monitor composti non è stato ripetuto sul lotto di test.
- Le viste 7 del lotto sono poche: 12 alle dimensioni casuali e 2 nella colonna.

Risultato: `outputs/shape-router-v2/lot-measure-emulator-shapes-test-random-v1.json`; sul volume, `/recvol/shape-router-v2/lot-measure-v2/`.

Distribuzione, 5 dicembre 2026. `tools/modal_train_shape_router.py::promote` ha scritto la testa misurata nell'artefatto del desktop (`dinov3-router.json`, SHA-256 `2ec6209f…`). Ha prima verificato che l'hash fosse quello registrato prima della misura (`79663d6c…`). Il lato d'ingresso è 448 e la soglia della testa è 0, quindi il router accetta al margine dell'app, 0,10. Backbone, riferimenti spaziali e rilevatore restano quelli del corpus HD. La testa a 224 px distribuita prima è in `outputs/shape-router-v2/rollback/`.

Verifiche dopo la distribuzione, tutte su dati di controllo:

- La suite completa su Modal ha mostrato due difetti che la misura sul lotto non poteva vedere. Un monitor scuro e uniforme veniva riconosciuto come Elenco Soggetti. In un desktop remoto il localizzatore leggeva l'intero desktop invece di cercarvi la finestra. Li correggono i punti 8 e 9.
- **Finestre strette.** Il gruppo di test di `emulator-shapes-v2` ha solo 17 viste sotto i 1400 px, e un solo errore lo porta al 94 %. Per questo è stato catturato un lotto di controllo di sole finestre strette, `emulator-shapes-control-small-v1`, con 45 dimensioni da 1029 a 1397 px. Il router riconosce la pagina in 400 viste su 408 del lotto e in 16 su 17 del gruppo di test: 416 su 425, il 97,9 %. Non accetta pagine per errore e rifiuta 45 Home su 45. Il test della fascia unisce i due insiemi, con la soglia del 97 % invariata.
- **Schermate vuote.** Il criterio del punto 8 non scarta alcuna delle 4.880 schermate di controllo. La più uniforme è una Home in una finestra di 3654 px, con deviazione 5,5; una pagina del flusso non scende sotto 6,3 (`outputs/shape-router-v2/app-probes/blank-stddev.json`, `blank-guard.json`).
- **Finestre del sistema, monitor composti.** Su 90 finestre di browser con la barra, il router riconosce 68 pagine su 71 come prima e non accetta alcuna delle 19 pagine fuori catalogo. Su 132 desktop remoti con una finestra annidata, il localizzatore trova la finestra con IoU almeno 0,9 in tutti i 132 casi. Il router riconosce 105 pagine su 108 e accetta una sola delle 24 pagine fuori catalogo: una Note che la testa accetta anche da sola. Prima della correzione il localizzatore dava la pagina giusta in 69 casi su 108. Leggendo l'intero desktop, la testa accettava 9 delle 24 pagine fuori catalogo (`locate-fixed.json`, `nested-window.json`).
- **Percorso del desktop.** Sui 481 monitor composti della misura precedente, il router riconosce 339 pagine su 385, come la testa congelata, e accetta per errore 10 pagine invece di 11 (`desktop-path-shipped.json`).
- **Tempi, 2 core.** Il primo fotogramma di una finestra del browser costa circa 2,2 s di mediana per la ricerca della pagina; prima la lettura diretta costava 0,74 s. I fotogrammi successivi della stessa finestra costano 0,35 s. Un cambio dei pixel della barra (titolo della scheda, indirizzo, indicatore di caricamento) fa cercare di nuovo la pagina. Una pagina annidata in un desktop remoto costa circa 3,1 s a ogni fotogramma che cambia.

Gli strumenti sono `::blank`, `::nested`, `::blank_guard_run`, `::locate_rerun`, `::desktop_shipped` e `::small_route` di `tools/modal_train_shape_router.py`. I risultati sono in `outputs/shape-router-v2/app-probes/`.

Una revisione indipendente del codice non ha trovato difetti gravi, ma cinque di media entità, tutti corretti con un test che prima falliva. Una finestra rifiutata in un desktop remoto restava in memoria: quando vi compariva una pagina, il rettangolo veniva accettato senza una nuova ricerca, e la guardia delle finestre parziali non scattava. Una schermata vuota pagava comunque la ricerca della finestra, circa 2 s. Una risposta incerta sulla finestra intera poteva ancora far leggere un desktop remoto per intero. La promozione non controllava il corpus d'addestramento e la forma della testa. Infine, tre test erano deboli. Le correzioni non toccano i percorsi misurati sopra: nei monitor composti non ci sono schermate vuote né risposte incerte sulla finestra intera.

Con tutte le correzioni la suite completa su Modal passa: 2.114 test, 22 saltati, nessuno fallito.

I test sono questi:

- `tests/test_text_views.py`: la regola sui quattro angoli dei riquadri del lettore.
- `tests/test_offline_extraction.py`: il lettore riporta la vista.
- `tests/test_local_extraction_client.py`: il nome della vista, lo scatto manuale, le letture senza vista, il catalogo assente, l'archivio di recupero e il riavvio.
- `tests/test_session_frames.py`: il formato della cattura in attesa.
- `tests/test_bper_capture_lifecycle.py`: la pagina inviata dal router, lo scatto manuale, la mappa e la stabilità. Per il punto 7: il fotogramma senza finestra non va al router, nemmeno con gli stessi pixel di una vista già instradata; la cattura resta in pausa e riprende al ritorno della finestra; con gli stessi pixel, una vista in attesa viene confermata e una già acquisita non viene acquisita di nuovo; lo scatto manuale funziona; il salto apre una nuova selezione.
- `tests/test_frame_normalize.py`: la finestra massimizzata di un monitor vicino non inquadra questo.
- `tests/test_capture_resilience.py`: l'avviso dice che la cattura è sospesa.
- `tests/test_dinov3_router.py`: il lato d'ingresso letto dall'artefatto; i corpus d'addestramento ammessi; il margine dell'app; il riconoscimento per forma e per fascia, con la fascia sotto i 1400 px che unisce il lotto di controllo delle finestre strette; un monitor vuoto e una finestra bianca senza pagina; la pagina annidata in un desktop remoto, rifiutata o localizzata; il desktop remoto della stessa dimensione della finestra del browser letta prima; la finestra del browser letta intera e cercata una volta sola.
- `tests/test_router_promotion.py`: la promozione scrive la testa misurata, solo quella, e rifiuta una testa diversa, addestrata fuori dai corpus ammessi, di forma diversa o che il desktop non sa eseguire.
- `tests/test_page_classifier.py`: una risposta incerta sull'intera finestra non fa leggere per intero un desktop remoto.
- `tests/test_bper_capture_framing.py`: una finestra trovata ma rifiutata viene cercata di nuovo quando cambiano i suoi pixel.
- `tests/test_bper_capture_lifecycle.py`, per il punto 8: dopo un fotogramma vuoto, con gli stessi pixel, una vista in attesa viene confermata e una già acquisita non viene acquisita di nuovo.
- `tests/test_screen_monitor.py` e `tests/test_bper_live_harness.py`: i tooltip delle schermate di riferimento sono adottati come Gestione Fidi, e l'oracolo dell'harness nomina la vista.

### Limiti noti

- La riga della Coda e il registro della scheda Cattura mostrano il nome con cui il fotogramma è stato catturato, Gestione Fidi e Garanzie. Il nome della vista letta appare nei dati e nella mappa, e anche nella Coda dopo un riavvio.
- Gli avvisi di salto guardano la pagina. Un operatore può passare da Elenco Soggetti a un tooltip prima che la pagina senza popup sia catturata. In questo caso nessun avviso dice che manca la vista 5, e lo mostra solo la mappa.
- Una lettura fallita di un tooltip resta registrata come vista 5. Una lettura riuscita della vista 7 o 8 non la sostituisce; la sostituisce solo una lettura riuscita della vista 5.
- La regola non accetta alcune letture sbagliate dell'OCR, come «1POTECA» dopo il trattino o «S5» al posto di «55». Sulle 1.173 viste di controllo lette dal lettore del desktop non compaiono. Sul lotto di test «S5-IPOTECA» compare in 2 viste 8 su 105, che diventano viste 5. La regola resta com'è: una correzione guidata dal lotto di test non si può verificare su quel lotto (ADR 0027), e ogni modifica richiede un lotto nuovo.
- La verifica sulle righe del desktop non copre due casi, perché il controllo non li contiene. Il primo è un tooltip di garanzia che non riempie alcun campo, come quello della fideiussione, che vale la vista 5. Il secondo è una riga «codice - nome» fuori dal tooltip: il rilevatore del desktop mette il codice della filiale sulla stessa riga della sua etichetta («Filiale: 9106-PORTANUOVA»), quindi l'ancora all'inizio della riga non scatta. Il primo caso è coperto solo da `tests/test_text_views.py`, il secondo da nessun test.
- Dal 5 dicembre 2026 il catalogo nomina le viste 7 e 8 dal contenuto: «Tooltip CONSAP DR BIS» e «Tooltip IPOTECA». I nomi vecchi, «(riga 1)» e «(riga 2)», restano nel campo `former_names`. Le sessioni salvate con quei nomi si riaprono sulle stesse viste con il nome nuovo, comprese le scelte di navigazione e le catture in attesa. I fotogrammi storici da video in `tests/fixtures/frames/` mantengono le etichette per riga con cui furono annotati, perché nessuno li ha riletti per contenuto.
- Prima del punto 7, quando il localizzatore non trovava la finestra su uno sfondo non uniforme, il router riceveva tutto il monitor. Nei fotogrammi di monitor composti, con la testa scelta, questi casi producevano 8 degli 11 riconoscimenti sbagliati, 4 dei quali su Home. Sullo stesso campione di controllo il punto 7 salta 42 fotogrammi su 481: 24 Home, 17 pagine fuori catalogo e una vista 8. Elimina 8 delle 11 accettazioni sbagliate, comprese tutte e 4 le Home, e perde una sola vista giusta: la vista 8 con la finestra oltre il bordo del monitor. Il campione è piccolo, con due fotogrammi per fascia di larghezza e vista. Sono monitor composti, non sessioni reali, e i casi senza finestra indicata dal sistema sono il caso peggiore.
- Una pagina in caricamento dentro una finestra del browser, con la barra visibile, non è di un solo colore e il localizzatore non vi trova la pagina. Il router la rifiuta come pagina fuori processo e non mette la cattura in pausa. Come dopo ogni fotogramma non riconosciuto, la stessa vista che torna può essere acquisita di nuovo, e le due letture si uniscono nella pratica.
- La soglia del punto 9 è tarata su barre e cornici disegnate sui monitor composti: attorno a una finestra con cornice la pagina lascia al più 18 px, in un desktop remoto almeno 60. Non è verificata su barre di browser reali.
- La finestra trovata in un desktop remoto comprende la sua barra del titolo e il bordo, quando li ha: circa il 5 % dell'immagine. Il lettore riceve quindi la pagina con quella cornice, come già prima per le pagine riconosciute, e ora anche nello scatto manuale di una pagina rifiutata.
- La memoria del punto 9 riconosce la finestra dai pixel della barra. Se una finestra della stessa dimensione con la stessa barra mostrasse un desktop remoto, il router leggerebbe la finestra intera finché la barra non cambia.
- Il punto 7 scatta solo quando nessuna finestra è indicata. Con il filtro del titolo vuoto, come nel `config.ini` distribuito, basta la finestra in primo piano sul monitor, o quella al centro del monitor, per inquadrare il fotogramma (`WINDOW_RECT`), anche se non contiene BPER: in quel caso decidono il riconoscimento e le guardie per gli altri applicativi (ADR 0042). Il desktop e la barra delle applicazioni non contano come finestra. Con un filtro configurato, una finestra con un titolo diverso non inquadra nulla, e il fotogramma viene saltato a meno che il router non trovi BPER nel monitor. Una finestra massimizzata su un monitor vicino entra in questo con il suo bordo invisibile di 8 px: non conta come finestra in primo piano, e decide quella al centro del monitor.

<a id="adr-0065"></a>

## Leggere dal testo la vista dell'Elenco e riconoscere la pagina senza la cornice della finestra che la ospita

La fonte dell’identità di una vista può essere testuale anche quando lo scatto è stato deciso dalla testa.

- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)

### Contesto

Elenco Pratiche ha tre viste nel catalogo: la tabella dei risultati con le prime colonne (1), la stessa tabella scorsa verso le ultime colonne (2) e il tooltip dell'evidenza B (3). Nel collaudo del 13 dicembre, in Edge massimizzato le tre viste sono state chiamate tutte «Colonne estese», in F11 un elenco scorso è diventato una volta «Gestione Fidi e Garanzie», e due volte la vista 3 è stata salvata come 2 ([EA-04](../problemi-edge-agent.md#ea-04)).

Il difetto si riproduce con l'emulatore e il router distribuito, senza il client. Ha due cause che si sommano.

**La testa vede ciò che la finestra disegna attorno alla pagina, che non ha mai visto in addestramento.** Il corpus contiene solo la pagina, cioè il viewport. Nel collaudo la cornice era la barra del browser, ma vale per qualsiasi programma che ospita la pagina. In una finestra la cui pagina riempie la finestra sotto una barra, il punto 9 dell'ADR 0050 faceva leggere al router l'intera finestra, barra compresa. In F11 la barra non c'è, e infatti le etichette del giro in F11 erano quasi tutte giuste.

**Le tre viste dell'Elenco sono quasi la stessa immagine.** A 1920 px di larghezza la vista 2 è la tabella spostata di 143-182 px e la vista 3 aggiunge un riquadro di circa 140 × 36 px. Sui logit della testa il margine fra una vista dell'Elenco e l'altra è fra 0 e 3, mentre quello fra la pagina e «altro BPER» è fra 14 e 28. Ogni variazione dell'inquadratura sposta quindi la vista, e ogni tanto anche la pagina.

Misura di partenza: 18 schermate dell'Elenco (due pratiche sintetiche, tre viste, finestre da 1920 × 1200, 1920 × 1072 e 1366 × 768) dentro 24 barre disegnate (quattro temi, tre altezze, con e senza barra dei preferiti), lette intere come faceva il client. Su 432 finestre la vista è sbagliata in 132: 127 volte è un'altra vista dell'Elenco e 5 volte «Gestione Fidi», sempre con la barra scura. La vista 3 è salvata come 2 in 76 finestre su 144. Anche senza barra una vista 3 a 1920 × 1072 dà un pareggio esatto fra le risposte 2 e 3.

L'ADR 0050 aveva scartato la lettura dal testo per l'Elenco perché sul controllo, fatto di sole pagine senza barra, la testa superava il 97 %. La misura non conteneva la condizione del campo.

### Decisione

1. **Il router riconosce la pagina, il lettore nomina la vista.** Le risposte 1, 2 e 3 del router valgono tutte Elenco Pratiche, come le risposte da 5 a 8 valgono Gestione Fidi (ADR 0050, punto 1). La soglia di stabilità e gli avvisi di salto usano la pagina. La cattura automatica consegna il fotogramma come vista 1 con il segnale `view_from_text`.
2. **La regola è nel lettore** (`src/edge-agent/text_views.py`, `elenco_view`), accanto a quella di Gestione Fidi. Il lettore riporta `_elenco_view` in ogni lettura, e il client lo usa solo per un fotogramma catturato come Elenco. Lo stesso vale per `_fidi_view`: prima un fotogramma dell'Elenco con il segnale avrebbe potuto prendere il nome di un tooltip di Gestione Fidi.
3. **Vista 3** quando una riga è per intero il tooltip dell'evidenza B, «Origination BSTORE». Gli altri tooltip dell'Elenco non contano: «BPI Mutui Origination Bstore» è il tooltip del codice Tipo, «Origination BSTORE Mediatori» e «Origination BSTORE Comparatori» sono di altre evidenze.
4. **Vista 1 o 2** dall'intestazione della tabella dei risultati. È la riga più in alto che contiene almeno due etichette di colonna. Se mostra `N°` oppure `Tipo` per intero è la vista 1, altrimenti è la vista 2. Sono le prime colonne a passare sotto ABI, NDG e Denom. quando si scorre, e `tipo` è un campo obbligatorio della vista 1: un fotogramma che non lo mostra non può essere una vista 1 completa. Un `Tipo` tagliato dalle colonne fisse («ipo») vale tabella scorsa. Senza intestazione leggibile resta la vista 1.
5. **I campi obbligatori sono quelli della vista letta.** Una lettura nominata vista 2 deve avere `creazione`, non i campi della vista 1.
6. **Lo scatto manuale tiene la vista scelta dall'operatore**, come per Gestione Fidi. È il rimedio quando la tabella mostra insieme le prime e le ultime colonne (vedi i limiti).
7. **Il router legge la pagina senza la barra in alto, di qualunque programma sia.** La regola non conosce il browser: non usa il suo nome né un'altezza fissa, cerca il bordo nei pixel. Dentro la finestra indicata dal sistema, quando il localizzatore trova un bordo sotto la cima della finestra, la testa classifica il ritaglio che parte da quel bordo e non più la finestra intera. Il bordo è di norma quello fra barra e pagina, ma può essere interno alla barra, per esempio fra la striscia delle schede e la barra degli indirizzi: in quel caso sopra la pagina resta una parte della barra. La memoria della finestra (dimensione e pixel della barra) resta, e riusa lo stesso ritaglio. Se il ritaglio non è una pagina del catalogo il fotogramma è rifiutato, e non prende il nome letto sulla finestra con la barra. A schermo intero, e quando il bordo non si trova, il router legge la finestra intera come prima.

La regola di `tools/view_rules.py` per l'Elenco, finora solo strumento di misura, è ora quella dell'app: lo strumento la importa. Rispetto a quella regola cambiano tre cose: la vista 3, la ricerca dell'intestazione (prima era la riga di «Denom.», che in una finestra stretta scorsa fino in fondo appartiene alla tabella sotto i risultati) e il `Tipo` tagliato.

### Indipendenza dal contenitore

Requisito del proprietario, 15 dicembre 2026: le pagine vanno riconosciute a prescindere dal browser. Il processo è multi-applicativo: oggi una parte è nel browser, domani una parte può essere un applicativo esterno su AS/400. L'agente deve riconoscere l'applicativo e ciò che contiene.

Questa decisione va in quella direzione per due aspetti e non la raggiunge per un terzo.

- **La vista viene dal testo.** Il testo della pagina è lo stesso in qualsiasi contenitore. La tabella `TEXT_VIEW_PAGES` associa a ogni pagina la sua regola, e un altro applicativo vi aggiunge le proprie.
- **Il ritaglio del punto 7 non dipende dal browser**, ma dalla forma «barra in alto con un bordo visibile».
- **La pagina viene ancora dall'immagine, e l'immagine dipende dal contenitore.** Lo mostra la misura qui sotto. Una cornice con un pannello di lato, o chiara, passa dal percorso generale del localizzatore, che questa decisione non tocca.

Misura del 15 dicembre, nel contenitore di sviluppo, con cornici disegnate e non con programmi veri: sei pagine di una pratica sintetica a 1912 × 1012 (le tre viste dell'Elenco, Soggetti, Gestione Fidi, Note) dentro sei cornici (pannello a sinistra da 48 e da 280 px sotto una barra, pannello a destra da 360 px, barra di stato in basso, cornice di un applicativo desktop con titolo, menu, bordi e barra di stato, solo pannello a sinistra) in tre temi, 108 finestre.

- **Pagina.** Giusta in 98 finestre con questa decisione e in 96 con il router di prima. Le 10 sbagliate lo erano già, e hanno due cause:
  - una pagina Note con un pannello a sinistra è chiamata «Elenco Soggetti» in 7 finestre su 9, in 6 delle quali il riquadro trovato è esatto. Nel caso controllato la testa, sul riquadro, risponde Note con punteggio 1,0. Ma dentro la finestra del sistema una pagina che tocca il bordo destro e inferiore è trattata come una finestra tagliata dal monitor, e il confronto per le finestre parziali (`classify_detailed_aligned`) risponde Soggetti;
  - un Elenco con un pannello scuro a destra è chiamato «Gestione Fidi» in 3 finestre: il riquadro comprende il pannello.
- **Riquadro.** Con le cornici scura e grigia non taglia mai la pagina: è esatto in 41 finestre su 72 e nelle altre 31 comprende una parte della cornice. Con la cornice chiara taglia la pagina in 21 finestre su 36, come prima di questa decisione, e il lettore riceve una pagina incompleta.

Riconoscere la pagina senza dipendere dal contenitore chiede una decisione a parte. Le strade sono due, non alternative: leggere dal testo anche la pagina, come qui la vista, e addestrare la testa con cornici attorno alle pagine. Un nuovo applicativo segue comunque la [procedura](../../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo): emulatore, corpus nativo, catalogo.

### Alternative scartate

- **Riaddestrare la testa su finestre con la cornice, come sola correzione.** Servirebbero cornici reali, di più programmi, temi e altezze, catturate in modo nativo: l'emulatore non le produce. Resta una strada per la pagina (vedi sopra), ma non per la vista: le tre viste resterebbero quasi la stessa immagine, come le quattro di Gestione Fidi nell'ADR 0050.
- **Togliere la barra con un ritaglio fisso.** L'altezza cambia con browser, zoom di sistema e barra dei preferiti.
- **Nominare vista 2 ogni fotogramma che mostra «Creazione».** Quando la tabella entra intera la stessa immagine vale per entrambe le viste. Nominarla 2 lascerebbe scoperta la vista 1, che ha più campi obbligatori.
- **Far valere una lettura per due viste** quando la tabella entra intera. Toglierebbe uno scatto manuale, ma cambia il significato di copertura, registro e versioni (ADR 0057, 0058). È una decisione a parte.

### Verifica

Tutte le misure qui sotto sono fatte nel contenitore di sviluppo, con l'emulatore, il router distribuito e il lettore del desktop (rilevatore e OCRia-nano). Non sostituiscono la misura sui lotti di controllo e di test su Modal, che resta da fare.

- **Prima e dopo, sulle stesse 432 finestre.** Prima: 132 viste sbagliate, 5 delle quali «Gestione Fidi». Dopo: la pagina è Elenco Pratiche in 432 su 432 e la regola nomina la vista giusta in tutte le 18 schermate. Con il solo ritaglio, senza la regola, la testa sbaglierebbe ancora 59 viste, 46 delle quali una vista 3 letta come 2: per questo servono entrambe le parti.
- **Ritaglio.** Con le barre scura, blu e grigia il localizzatore trova il bordo fra barra e pagina al pixel in 324 finestre su 324. Con la barra chiara non lo trova: in 102 finestre su 108 il router legge la finestra intera come prima, e nelle altre 6 (barra da 96 px a 1920 × 1072) restituisce un sotto-riquadro della pagina, come già faceva prima di questa decisione. Il lettore del desktop, sul fotogramma così come gli arriva in questi 108 casi (la finestra intera in 102, il sotto-riquadro in 6), nomina la vista giusta in tutti.
- **Altre pagine.** Soggetti, Gestione Fidi e Note di due pratiche a 1912 × 1012 sotto le stesse 24 barre, 144 finestre: la pagina è giusta in tutte, prima e dopo, e il ritaglio non entra mai nella pagina. Parte dall'inizio della pagina in 123 finestre e da un bordo interno alla barra in 6 (resta in alto una parte della barra da 128 px). Nelle altre 15, con la barra chiara, il localizzatore restituisce come prima un riquadro senza gli ultimi 47 px a destra.
- **Regola sul testo, emulatore.** 263 schermate di 11 pratiche sintetiche a 18 dimensioni di finestra, da 848 × 679 a 2560 × 1313, lette dal lettore del desktop: 252 viste giuste. Le 11 sbagliate non contengono la differenza: 7 viste 2 a 2560 px, dove la tabella entra intera e l'immagine è quella della vista 1, e 4 viste 3 a 848 px, dove la finestra taglia il tooltip.
- **Regola sul testo, schermate reali.** 48 schermate dell'Elenco delle pratiche di addestramento e di controllo dell'archivio (`data/dataset`), usate come riscontro di fedeltà e non come dati di un modello (ADR 0044). Le 5 con il tooltip dell'evidenza B sono vista 3. Le 9 con un altro tooltip non lo sono. Le 10 senza `N°` né `Tipo` intero in intestazione sono vista 2, le altre 33 vista 1.
- `tests/test_text_views.py`: le tre viste, le letture approssimative dell'OCR (`N` senza il grado, `Tipoγ`), il `Tipo` tagliato, gli altri tooltip, la finestra stretta scorsa fino in fondo, una riga di filtro sopra la tabella, i due formati di riquadro.
- `tests/test_offline_extraction.py`: il lettore riporta `_elenco_view`.
- `tests/test_local_extraction_client.py`: il fotogramma prende la vista letta, anche in Coda; lo scatto manuale tiene la sua; senza vista letta resta com'è e va in verifica; i campi obbligatori sono quelli della vista letta; ogni pagina usa solo la propria vista.
- `tests/test_bper_capture_lifecycle.py`: le viste 1, 2 e 3 sono consegnate come Elenco con `view_from_text`; lo scatto manuale no; la mappa mostra la vista letta.
- `tests/test_page_classifier.py`: la finestra del browser è letta senza barra, anche dalla memoria e senza una nuova ricerca; un ritaglio che non è una vista non prende il nome letto con la barra; lo schermo intero è letto intero.
- `tests/test_dinov3_router.py` e `tests/test_screen_monitor.py` (lenti, su Modal): aggiornati al nuovo ritaglio e alla pagina Elenco, **non ancora eseguiti**.

### Limiti noti

- **Tabella intera o quasi.** Se l'intestazione mostra insieme `Tipo` e `Creazione`, il fotogramma è la vista 1 e la vista 2 obbligatoria resta mancante finché l'operatore non sceglie «Risultato ricerca - Colonne estese» e preme **Acquisisci ora** ([guida](../navigazione-edge.md#se-una-lettura-non-compare-nella-pratica)). Succede a 2560 px con l'emulatore e, nelle schermate reali a circa 1915 px, in 33 casi su 48. Prima la scelta fra 1 e 2 dipendeva dall'inquadratura; ora è sempre la 1.
- **Bordo interno alla barra.** Quando il localizzatore si ferma su un bordo dentro la barra, la testa vede ancora una parte della barra. Nelle misure è successo in 6 finestre su 144 e la pagina è rimasta giusta.
- **Altri contenitori.** Vedi [Indipendenza dal contenitore](#indipendenza-dal-contenitore): pannelli laterali e cornici chiare possono ancora dare la pagina sbagliata o un ritaglio che taglia la pagina.
- **Barre chiare.** Una barra quasi bianca sopra una testata quasi bianca non dà un bordo che il localizzatore trovi. Il router legge allora la finestra intera, come prima. La vista viene comunque dal testo, ma la pagina può ancora essere sbagliata. Non è stato provato su barre reali di Chrome ed Edge.
- **Numero pratica coperto.** Nella vista 2 le colonne fisse coprono `N°`. L'attribuzione della lettura resta quella di [EA-05](../problemi-edge-agent.md#ea-05).
- **La schermata di riferimento 1** della pratica 51350695 (847 × 678) è già scorsa: non mostra `N°` né `Tipo`, e il suo valore `tipo` nell'archivio è vuoto. La regola la nomina vista 2.
- **Legenda Icone.** Una riga della finestra della legenda che fosse esattamente «Origination BSTORE» sarebbe letta come vista 3. Non è stata provata.
- **Regola non misurata sui lotti.** `tools/view_rules.py` era congelata prima della lettura del controllo (ADR 0049). La regola nuova va misurata sul controllo e, una sola volta, sul lotto di test (ADR 0027).
- Le sessioni salvate prima di questa decisione si riaprono come sono: un fotogramma già catturato come vista 2 o 3 tiene il suo nome.
