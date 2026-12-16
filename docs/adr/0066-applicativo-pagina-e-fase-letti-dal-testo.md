# 0066 — Riconoscere dal testo l'applicativo, la pagina e la fase di una schermata

- **Stato:** Proposto; quando il testo non nomina la pagina, lo scatto tiene quella della testa dello schermo dalla [0071](0071-la-testa-decide-lo-scatto.md)
- **Data della proposta:** 2026-12-15
- **Integra:** [0065](0065-vista-elenco-letta-dal-testo.md), di cui chiude in parte la sezione «Indipendenza dal contenitore», e [0050](0050-vista-gestione-fidi-letta-dal-testo.md)
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)

## Contesto

Requisito del proprietario, 15 dicembre 2026: il client deve riconoscere quale applicativo, quale pagina e quale eventuale fase sta mostrando il desktop. Ogni passo del processo può essere un programma qualsiasi: una pagina della PEF dentro un browser, una schermata di un terminale AS/400, un documento di Word. Se c'è un browser, fa parte di ciò che si riconosce, ma nessuna regola può dipendere da un browser.

Fino alla 0065 la pagina veniva solo dall'immagine: la testa DINOv3 guarda il riquadro che il localizzatore trova nella finestra. L'immagine dipende da ciò che la finestra disegna attorno alla pagina. La misura della 0065 su 108 finestre con cornici diverse dalla barra in alto ha dato la pagina sbagliata in 10: una pagina Note accanto a un pannello chiamata «Elenco Soggetti», un Elenco accanto a un pannello scuro chiamato «Gestione Fidi». Correggere il ritaglio cornice per cornice non porta a un riconoscimento che valga per un altro applicativo.

Il testo della schermata, invece, è lo stesso in qualsiasi contenitore e a qualsiasi dimensione, e il lettore lo ha già: ogni scatto passa dall'OCR prima di LiLT. La 0050 e la 0065 leggono dal testo la vista. Questa decisione legge dal testo anche l'applicativo, la pagina e la fase.

## Decisione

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

## Cosa resta al router

Il router decide ancora quando una schermata è stabile e vale uno scatto, dice da che lato della pratica si è, e dà la pagina quando il testo tace. Finché è il router a far partire lo scatto, una schermata che il router non riconosce non viene letta: il riconoscimento dal vivo, senza l'immagine, è il passo successivo (vedi sotto).

## Alternative scartate

- **Correggere il localizzatore per le cornici che sbaglia** (pannello laterale, cornice chiara). Ogni contenitore nuovo chiederebbe un'altra correzione, e non direbbe nulla su un applicativo diverso dalla PEF. Era la strada su cui il proprietario ha fermato il lavoro.
- **Addestrare la testa con cornici attorno alle pagine.** Servono cornici reali di più programmi catturate in modo nativo, e ogni applicativo nuovo chiede un corpus e un addestramento. Resta possibile per decidere quando scattare, non per dare il nome.
- **Regole scritte nel codice**, come il controllo `is_bper_ocr_screen`. Ogni applicativo sarebbe una modifica al lettore.
- **Riconoscere il programma dal titolo o dal processo della finestra.** Il sistema dice quale programma ospita la schermata, non che cosa mostra: una PEF in un browser e un'altra pagina nello stesso browser hanno lo stesso processo. È il primo dei tre livelli e si aggiunge al testo, non lo sostituisce (vedi sotto).
- **Mandare in verifica ogni scatto di cui il testo non nomina la pagina.** Una pagina Note scorsa oltre il titolo è una lettura buona che il router nomina bene: andrebbe in verifica senza motivo.

## Verifica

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

## Limiti noti

- **Il primo livello non c'è ancora.** Quale programma ospita la schermata (browser, terminale, Word) lo dice il sistema operativo, con processo, titolo e classe della finestra, che il client già legge. Non è ancora usato per il riconoscimento e va provato su Windows.
- **Lo scatto parte ancora dall'immagine.** Vedi «Cosa resta al router».
- **Pagine scorse oltre le loro scritte.** Una pagina Note senza il titolo in vista non è nominata dal testo e tiene il nome del router: 2 schermate reali su 20.
- **Nota letta da uno scatto proposto come altra pagina.** L'immagine originale per le note lunghe (ADR 0064) è conservata solo quando il router propone Note. Se il router propone Gestione Fidi e il testo mostra Note, la nota è letta senza.
- **Fase non verificata su dati reali**, e non letta quando il Navigatore è fuori dalla vista o la sua intestazione aperta è troppo rovinata (8 pagine reali su 96). Oggi è riportata nella lettura e non è usata da nessuna regola.
- **Passi del Navigatore.** L'elenco dei passi viene dalle schermate viste. Un passo sconosciuto sopra quello della pagina lascia la fase vuota.
- **Due controlli sul testo.** `is_bper_ocr_screen` decide ancora se una lettura è fuori dal flusso, con scritte proprie nel codice. Va ricondotto alle regole del catalogo.
- **Regole non misurate sui lotti.** Le scritte sono scelte guardando emulatore e schermate reali di addestramento e controllo. Vanno misurate sul controllo e, una sola volta, sul lotto di test (ADR 0027).
- Le sessioni salvate prima di questa decisione si riaprono come sono. Uno scatto in attesa salvato con il segnale, se riletto, prende la pagina che il testo mostra.

## Passi successivi

1. Riconoscimento dal vivo: far decidere lo scatto allo stesso motore, così che una schermata sia riconosciuta senza l'immagine e un applicativo nuovo non chieda un addestramento.
2. Primo livello: il programma che ospita la schermata, dal sistema operativo.
3. Un applicativo vero oltre la PEF, seguendo la [procedura](../../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo).
