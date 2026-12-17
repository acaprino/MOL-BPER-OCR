# Simulatore di Nuova PEF

Il generatore di [desktop multiapplicativi](../data/desktop-multiapp/README.md) comprende un [piano ripetibile](desktop/plan.py), un [acquisitore Chromium](desktop/capture.py), [azioni](desktop/actions.js) e [annotazioni di visibilità](desktop/evidence.js). Espone un insieme di casi in memoria separato dal catalogo SQLite e dalla modalità di riferimento.

Per i dataset dei modelli, acquisire le schermate dell'emulatore in PNG alla risoluzione nativa
HD. I fotogrammi estratti dalle registrazioni restano fonti per ricostruire e verificare il
comportamento dell'emulatore. Ogni pratica sintetica appartiene a un solo split.

I comandi si eseguono dalla radice del repository. Il percorso dell’operatore è descritto nella guida. Il confronto con la registrazione del 26/11/2026 riporta i riscontri su PEF 3.0 e PEF 2.0. [Guida a PEF](../docs/guida-pef.md) · [Confronto con la registrazione](../docs/registrazione-pef-2026-11-26.md) · [Prove dal vivo e in replay](live_test_README.md)

## Percorso multiapplicativo dei mutui

La [guida operativa](../docs/processo-operativo-data-entry.md) descrive ingressi, azioni, dati, esiti e recuperi. Aprire il [registro filtrabile](../data/processo-mutui/registro.html) dalla copia locale. Per crearne una copia eseguire `python -m tools.registro_data_entry --out outputs/Registro-BPER.html`. Le pagine nel menu **Verifica data entry** distinguono la chiusura locale, le integrazioni, la restituzione e l’inoltro in Workflow. Il simulatore e l’export usano la stessa estensione del [grafo](../data/processo-mutui/README.md).

[Confronto locale, video e tempi per funzione](../docs/processo-operativo-data-entry.md#confronto-con-le-registrazioni) · [Decisioni sulla chiusura](../docs/adr/0075-catalogo-mutui.md)

Avvia `python bper-emulator/serve_bper_simulator.py` dalla radice del progetto. Apri [Ricerca incarichi](http://127.0.0.1:8765/?percorso=qsearch&caso=mutui-001&guida=1) oppure premi **F3** nel simulatore. Il catalogo iniziale e le scorciatoie di cattura restano disponibili senza `percorso`.

- Usa **F3** o **F4** per mostrare e nascondere la guida. Nel terminale FICS usa **F4**. Seleziona un caso e una pagina, oppure prosegui con le azioni disponibili. **Esc** chiude la guida o torna al passaggio precedente. Il selettore della pagina permette di studiare anche le alternative. I cambi di stato avvengono tramite le azioni del grafo. **Ripristina caso** ricomincia con i dati iniziali.
- I parametri `caso=mutui-001` e `percorso=qsearch` identificano la pratica e il nodo. `guida=1` apre il pannello e `fermo=1` trattiene il caricamento per una cattura. L’[atlante](../data/processo-mutui/indice.html) contiene collegamenti diretti per tutti i nodi. La configurazione è disponibile in `/api/mutui.json`.
- I [366 esercizi e le quattro varianti](#catalogo-dei-366-esercizi) sono sintetici. Le modifiche restano nella sessione e non alimentano SQLite, il catalogo OCR o servizi della banca. L’esportazione HTML include la guida e le viste. Per aprirla localmente usa **F3** dalla pagina iniziale.
- Per riprodurre [ATT → LAV](http://127.0.0.1:8765/?percorso=p1&caso=mutui-005) apri il menu della seconda tabella e scegli **Avvia Lavorazione**. Torna all’elenco per verificare la posizione della riga. Per [ABB](http://127.0.0.1:8765/?percorso=menu&caso=mutui-008) prova **Visualizza Pratica**. Per controllare una garanzia sulla seconda riga apri [CONSAP dopo l’ipoteca](http://127.0.0.1:8765/?percorso=p7&caso=mutui-013).
- In [Inserimento immobile](http://127.0.0.1:8765/?percorso=property&caso=mutui-003) confronta la visura in secondo piano. Modifica il foglio e salva. Apri **Report Server → View Report** e confronta i dati catastali. La matrice è esportabile in Excel e CSV.
- Per [completare la Checklist](../docs/processo-operativo-data-entry.md#ripetere-la-chiusura), copia la Nota Checklister da Dati aggiuntivi. In **Note → Inserisci** scegli **Note Arad** o **Nota Anal** secondo il caso. Esporta la matrice **Excel** aggiornata da Report Server. In **Documenti → Imbarca** seleziona il file appena scaricato, con categoria **Pratica** e tipo **Altro doc richiedenti**. In **Workflow** controlla l’attributo e premi **Esegui transizione**. I controlli sono simulati. Ripeti l’esportazione e l’imbarco dopo un salvataggio dei dati. I file restano sul computer.
- Per riprodurre [PEF 2.0 autonoma](http://127.0.0.1:8765/?percorso=note_open&diretta=1) usa `diretta=1`. Per una cattura stabile combina `fermo=1` e `loading=off`.
- Nel [terminale FICS](http://127.0.0.1:8765/?percorso=f11&caso=mutui-012) usa **Invio** per proseguire, **F12** per tornare e **F3** per il menu iniziale. Alla seconda comparsa del menu la scelta della prestipula è **30**. **F4** apre la guida. Il percorso ricostruisce le nove viste di riferimento. Le altre funzioni elencate dal terminale non sono operazioni simulate singolarmente.

La [guida ai dodici esempi](../docs/processo-mutui.md) distingue riscontri, alternative e ipotesi. La ricostruzione riguarda il percorso della pratica. I documenti e le finestre di supporto sono facsimili. Le voci fuori da questo percorso, le autorizzazioni, i servizi esterni e i vincoli del sistema bancario non sono certificati. La guida usa Word come controllo negativo. Il piano include anche una simulazione di Word nel processo, marcata come estensione. Per acquisire i desktop vedi [desktop-multiapp](../data/desktop-multiapp/README.md).

## Catalogo dei 366 esercizi

[Indice per operatore](../data/processo-mutui/catalogo.csv) · [Dati e soluzioni](../data/processo-mutui/casi.jsonl) · [Distribuzioni e impronta](../data/processo-mutui/copertura.json) · [Processo](../docs/processo-mutui.md)

Il [questionario operativo per MOL (Word modificabile)](../docs/Mutui-BPER-evidenze-e-questionario-MOL.docx) riunisce le evidenze del 17 dicembre 2026. La sezione M08 illustra le dodici anomalie. L’allegato 2 distingue le prove sul catalogo (`5ab4ea8`) da quelle sul data entry (`6ba3eb9`). L’allegato 3 raccoglie i punti aperti interni.

[Cercare una pratica](#trovare-una-pratica) · [Varianti](#varianti-della-sessione) · [Copertura](#dai-riscontri-alla-copertura) · [Dodici anomalie](#riprodurre-gli-audit) · [Rigenerazione](#riprodurre-e-verificare)

### Trovare una pratica

Apri [Ricerca incarichi](http://127.0.0.1:8765/?percorso=qsearch&caso=mutui-001&guida=1) con la guida attiva.

- Filtra il selettore per numero, NDG principale, nome, prodotto, canale, intermediario, esito o codice di anomalia. Scegli la pratica. **Traccia e risultato atteso** espone passaggi, eccezioni e campi con fonte, destinazione e valore.
- Per cercare da Q-Task, ad esempio, digita `7810366`. Azzera eventuali filtri di stato e macrofase e includi l’archivio. Nella Ricerca Pratica PEF del percorso mutui usa `88000366`. Il [CSV](../data/processo-mutui/catalogo.csv) è in UTF-8 con separatore punto e virgola. Importa le chiavi come testo.
- Per controllare una surroga apri [mutui-061](http://127.0.0.1:8765/?percorso=matrix&caso=mutui-061&guida=1). Confronta il residuo al centesimo con il capitale nella matrice e in FICS. Per la sola valutazione reddituale prova il voucher [mutui-063](http://127.0.0.1:8765/?percorso=qcase&caso=mutui-063&guida=1), privo di immobile e ipoteca.
- Il cambio di pratica conserva nella pagina i dati e le bozze per caso. **Ripristina caso** ricrea la copia corrente. Il ricaricamento azzera tutte le copie. Le modifiche in Q-Task possono divergere dai documenti consultati. La guida conserva sempre la soluzione iniziale. Il [percorso di chiusura](../docs/processo-operativo-data-entry.md#ripetere-la-chiusura) richiede nota, matrice aggiornata, allegato e attributo coerente.

### Varianti della sessione

In **Variante di esercitazione** scegli uno dei quattro scenari del [registro operativo](../data/processo-mutui/registro.html). Le varianti conservano dati e bozze separati dagli esercizi di origine. La [guida](../docs/processo-operativo-data-entry.md) descrive condizioni e recuperi.

| Variante | Caso base | Cosa verificare |
|---|---|---|
| `mutui-bm-check` | 067 | BStore con BM, valutazione del documento obbligatorio mancante |
| `mutui-att-review` | 139 | ATT / IST con Fidi bloccati, Q-Task in Compilazione PEF |
| `mutui-abb-review` | 055 | ABB / IST con Q-Task in Attesa delibera |
| `mutui-pef-only` | 064 | Consultazione PEF senza incarico Q-Task |

Le 78 pratiche della Home PEF e di SQLite per l’OCR restano separate. La versione precedente del percorso mutui comprendeva 12 esempi ripetuti su quattro gruppi di anagrafiche. I primi 48 identificativi mantengono famiglia, stato di ingresso e ripartizione delle catture. I dati correnti sono rigenerati. Per esempio, nella 009 il preventivo lavori sale da 31.000 a 148.400 euro per giustificare la richiesta di 106.000 euro. Le [800 immagini storiche](../data/desktop-multiapp/README.md#perimetro-e-split) conservano i dati della cattura originale e servono alla consultazione e al controllo congelato. Tutti i 366 esercizi, comprese le 318 pratiche aggiunte, restano fuori dall’addestramento.

### Dai riscontri alla copertura

Il confronto usa [indice e registrazioni V01–V12](../data/recordings-index/video.csv), [catalogo delle osservazioni](../data/recordings-index/catalogo-unificato.json), [processo e audit](../docs/processo-mutui.md) e [grafo](../data/processo-mutui/grafo.json). Gli SHA-256 dei dodici originali sono stati riscontrati con l’indice. La verifica diretta ha riguardato fotogrammi campione. Per le spiegazioni a voce e gli intervalli estesi si è usata la documentazione del processo. I tempi in tabella sono minuti e secondi dall’inizio del video.

| Aspetto da ampliare | Esempi e riscontro | Copertura di `mutui/2` |
|---|---|---|
| Finalità oltre l’acquisto ordinario | V03 37:18, V06 23:58 e 38:27, V10 41:08, V12 01:05 e scheda P_V12 | 23 varianti, fra cui SAL, costruzione, surroga Green o Fondo, sostituzione con liquidità, consolidamento, frontalieri e voucher |
| Canali e produttori | V02 06:49, V04 per gli allegati, V08 per il mandato | 7 canali, 98 coppie prodotto e canale. Separati BMB con B o BM, BMM, BMS, comparatore, presentatore e deroga |
| Stato della pratica e dell’incarico | V05 e V06 per riesame e abbandono, V09 24:47 per la checklist | 10 combinazioni PEF, fase e Q-Task. Inclusi APP a fase vuota, SOS, VEP, PRO, DEL e incarichi in attesa |
| Persone e ruoli | V03 e V06, soggetti e atto originario | 576 persone fisiche, 137 cointestatari, 37 fideiussori, 19 terzi datori e 17 coobbligati oltre ai 366 mutuatari. Il Fondo è un soggetto distinto |
| Redditi e famiglia | V02 e V06 23:17, riscontri documentali e controlli descritti a voce | 13 professioni, autonomi con dato annuo, dipendenti a 13 o 14 mensilità, pensionati, nuclei da 1 a 6 componenti |
| Immobili | V05 06:06, V06 33:47, V07 07:12 | 207 pratiche con più unità, 8 categorie, 8 provenienze e 6 voucher senza immobile. Pertinenze, terreni, donazioni, successioni e aste |
| Fidi e garanzie | V01 04:12, V08 07:42, V10 per il debito originario | 23 pratiche con due fidi, 157 con 177 rapporti preesistenti, di cui 37 interni. Ipoteca di primo o secondo grado, fideiussione e tre codici Fondo |
| Durata e costi | V03 37:18, V05 15:11, V06 23:36 | 7 tipi di tasso, 10 durate da 96 a 360 mesi, 54 importi di istruttoria. 224 capitali non multipli di mille euro, 30 con centesimi |
| Fascicolo e note | V09 24:47, V11 28:18 e checklist | 4.705 documenti presenti, 28 mancanti, 10 incompleti, 11 scaduti. Note PEF da 123 a 861 caratteri |
| Limiti ed eccezioni | V05 e V06, sezione audit del processo | 12 anomalie di audit, linea assente nella 008, LTV esattamente al 100% nella 072, deroghe 073 e 074. Otto esiti operativi |

`flow.source` indica un riscontro affine. Il riferimento non attesta che sia stata osservata l’intera combinazione. Il valore nullo indica una variante di catalogo. I pesi simulano una popolazione per esercitazioni, senza stime sulla frequenza effettiva nella banca. Le varianti rare hanno posti riservati. Per gli altri casi il generatore estrae prima il prodotto e condiziona canale, importo, garanzie, età, reddito, documenti e condizioni sul profilo ottenuto.

### Riprodurre gli audit

Nella guida cerca uno dei codici da `AUD-01` a `AUD-12` e confronta le fonti della pratica. La colonna finale riporta la soluzione simulata. Per documentare una rettifica o una regola di canale usa la scheda M08 corrispondente nel questionario.

| Caso e codice | Fonte | Cosa confrontare | Decisione nell’esercizio |
|---|---|---|---|
| 049 · AUD-01 | V05 06:22 | Garanzia 456 in luogo di 457 | Abbandonare la richiesta BStore |
| 050 · AUD-02 | V05 06:06 | Due C6 e domanda Fondo | Segnalare le pertinenze e abbandonare |
| 051 · AUD-03 | V05 15:01 | Tasso vuoto in PriceLab e tariffa ICA001 | Recuperare il tipo tasso dal listino |
| 052 · AUD-04 | V05 38:15 | Note Arad e modulo firmato per seconda casa | Correggere la nota |
| 053 · AUD-05 | V06 00:55 | Produttore mediatore e pratica BMS | Ricaricare sul canale corretto |
| 054 · AUD-06 | V06 06:25 | Capitale superiore alla perizia | Verificare LTV e requisiti |
| 055 · AUD-07 | V06 11:22 | Rinuncia ABB e Q-Task in attesa | Riconciliare gli stati |
| 056 · AUD-08 | V06 13:02 | Prima casa e nota al deliberante | Restituire per chiarimento |
| 057 · AUD-09 | V06 23:36 | 360 mesi in proposta, di cui 6 di preammortamento | Riciclare con 354 mesi di ammortamento |
| 058 · AUD-10 | V06 23:17 | Affitto del garante e contratto assente | Richiedere giustificativi |
| 059 · AUD-11 | V06 33:30 | OMV difforme e valore attuale vuoto | Riscontrare GEP e integrare Q-Task |
| 060 · AUD-12 | V06 38:24 | Cointestazione e ruolo nell’atto | Abbandonare la surroga difforme |

I casi 058 e 059 simulano anche controlli citati a voce. I valori sono costruiti per produrre il conflitto. I documenti carenti sono elencati a parte per soggetto. La 003 conserva il passaggio documentato con prima erogazione SAL da chiarire. Nelle altre checklist le carenze impediscono il passaggio a Compilazione PEF. L’esito di riesame può richiedere un’azione umana esterna alla simulazione.

### Leggere una riga di casi.jsonl

- La radice contiene identificativi e dati PEF, soggetti, fidi, garanzie e nota. `flow` contiene le fonti economiche, le persone, i rapporti, i documenti, gli immobili e i valori iniziali di Q-Task. I dati personali provengono da componenti inventati. Per i recapiti si usa `example.invalid`. Il controllo confronta nomi completi e NDG con l’archivio locale. Restano i codici di catalogo e i riferimenti istituzionali.
- `exercise.initial` registra le chiavi e gli stati di partenza. `route` e `actions` descrivono il percorso consigliato. Un’azione `F3 · nodo` indica l’apertura tramite guida di un’altra vista. Nel terminale si usa F4. Queste aperture non eseguono transizioni. La traccia PEF usa Visualizza. La scelta facoltativa Avvia Lavorazione porta invece ATT a LAV.
- `fields` registra per ciascuna chiave applicabile le fonti da confrontare, la destinazione e il valore da riportare. Le liste seguono l’ordine dei soggetti fisici o delle unità. Il catalogo comprende 100 percorsi distinti e 109 chiavi di trascrizione. Il manifesto conta una volta per pratica ciascuna chiave utilizzata. `anomalies` registra il conflitto, il confronto atteso, l’azione e il tempo video. `exceptions` conserva le carenze documentali.
- `expected` riporta risultato, azione, stati, possibilità di avanzamento, attributo e i 29 campi della matrice `ma_01…ma_29`. Il report mostra anche i soggetti e gli immobili ulteriori.

Gli importi interni sono interi in centesimi, le durate in mesi e i tassi, lo spread, l’imposta percentuale e il rapporto rata/reddito in punti base. `coverage` e `mortgagePct` sono percentuali intere. La rata mensile a regime usa l’ammortamento francese sul capitale al TAN iniziale per i mesi al netto del preammortamento. Le rate ancora attive e la spesa d’incasso entrano nel rapporto con il reddito mensile di richiedente ed eventuale cointestatario. Il Fondo e i garanti non contribuiscono a tale reddito. Per una surroga il capitale è il residuo da estinguere. Per gli impegni ancora attivi il debito residuo è il valore attuale delle rate rimanenti. Nella 059 la vecchia ipoteca di primo grado rimane tra le garanzie in essere, separata dalla nuova di secondo grado. Per un SAL il valore finale simulato somma stima attuale e lavori. Indici, spread, soglie di età e sostenibilità sono ipotesi didattiche. Non rappresentano un preventivo, un piano prospettico dei tassi o una delibera.

### Riprodurre e verificare

Dalla radice del repository con Python 3.12, il comando senza opzioni rigenera i tre file in memoria e fallisce anche per una sola differenza di byte. L’opzione `--write` sostituisce i file dopo i controlli. Riavvia il server dopo una pubblicazione perché il contenuto HTTP è tenuto in memoria.

```bash
python bper-emulator/mutui_check.py
python bper-emulator/mutui_check.py --write
python bper-emulator/mutui_check.py --seed prova --out work/mutui-prova --write
python bper-emulator/mutui_check.py --seed prova --out work/mutui-prova
```

Il [generatore](mutui.py) usa una sequenza separata per versione, seme e progressivo. Il seme pubblicato è `bper-mutui-2026-12`. Una variante richiede un’altra directory. Il [piano](mutui_plan.py) collega fonti e destinazioni al grafo. Il [controllo](mutui_check.py) verifica identità, legami, totali, sostenibilità, documenti, campi, percorsi, esiti e soglie di varietà. Un’anomalia ammette la sola differenza descritta per quel caso.

I [test Python](../tests/test_mutui_catalog.py) includono alterazioni deliberate dei dati e semi alternativi. I [test del browser](../tests/browser/bper_mutui.cjs) confrontano le matrici visualizzate delle 366 pratiche con le soluzioni e provano su casi mirati ricerche, modifiche, passaggi e allegati. Le immagini del lotto di addestramento restano soggette ai [controlli dedicati](../tests/test_mutui_workbench.py).

## Catalogo PEF originario

Il simulatore riproduce il contenuto web di Nuova PEF. Al primo avvio crea il database SQLite `.tritech/local/bper-synthetic.sqlite3`, con 78 pratiche sintetiche (64 inventate e 14 `tip-NN`, una per tipologia osservata nel vero applicativo), 12 filiali, 150 anagrafiche, 88 fidi e 107 garanzie. Le otto tipologie di richiesta includono surroghe con centesimi, mutui con garanzia pubblica, acquisti con due linee di credito e mutui presentati da un mediatore creditizio (BMM, o BMB con l’evidenza BM). Le relazioni SQL legano ciascuna garanzia al fido e ciascun soggetto alla pratica. Importi, scadenze e note possono così essere confrontati fra le schermate. Ogni pratica ha anche la sua Scheda Privati (dipendenti, pensionati e autonomi) e un ruolo, `sintetica`. Sette pratiche sono di pensionati (richiedenti di almeno 62 anni). Un autonomo ha TIPO CONTRATTO «LAVORATORE AUTONOMO», una mensilità e come «Retribuzione annua netta» il reddito annuo della nota della Scheda; «NON CENSITO» compare solo per un datore di lavoro con un nome che non è un cliente censito. L'ultima validazione scrive il suffisso relativo in giorni sotto i 7, poi in settimane fino a 4, poi in mesi, contando da una data fissa (23/11/2026) a ogni lettura; il campo estratto lo conserva. Sotto USCITE CONTINUATIVE compaiono AFFITTO per una casa in locazione e PRESTITO AL CONSUMO o CESSIONE DEL QUINTO per la rata CRIF della nota PEF, ciascuna presente due volte su tre e con AFFITTO per primo: nel seed 29 schede su 64 non hanno righe, 29 ne hanno una e 6 due (`demo` due). Lo schema del database ha una versione (ora 12): il database predefinito più vecchio viene rinominato in `bper-synthetic.v<N>.bak.sqlite3` e ricostruito, uno indicato con `--db` viene rifiutato. Il catalogo si allarga con `--profiles FILE` (ripetibile, mai caricato in automatico): `bper-emulator/profiles/generated-set-01.json` contiene 40 pratiche fittizie scritte a mano, tra cui pensionati, autonomi, pratiche cointestate, note molto lunghe e nomi lunghi. Il formato dei file è descritto in `bper-emulator/bper_profiles.py`, che lo valida e rifiuta ogni NDG o nome uguale a uno dell'archivio reale. Ogni scheda di un file di profili porta `details.outgoings`, la lista delle righe delle Uscite (`[]` se non ne ha): senza, il file è rifiutato, anche se il formato resta `bper-emulator-profiles/1`.

Con doppio clic su `bper-emulator\run_bper_emulator.bat` il server parte e il browser si apre da solo. Il launcher usa `.venv`, altrimenti `py -3.13` o `py -3.12`, e passa gli argomenti al server (`--include-reference`, `--port`, `--export`, `--db`). Dal terminale:

```bash
python bper-emulator/serve_bper_simulator.py
```

Apri [il simulatore locale](http://127.0.0.1:8765/) e cerca per NDG, denominazione o numero pratica. Il menu a tre puntini della riga apre i soggetti della pratica selezionata; un clic sulla riga non fa nulla. La lista scorre in orizzontale con ABI, NDG e Denom. bloccate a sinistra ed Evidenze a destra. **Avvia Step Succ.** apre fidi e garanzie. I tooltip mostrano la descrizione della riga puntata. **Ricerca Pratica** torna al catalogo. Nella scheda esterna **PEF 2.0 – Pratica**, soggetti, fidi e note appartengono alla sezione **Dettaglio Pratica**. La voce adiacente **Cruscotto Pratiche** riproduce l’etichetta visibile nelle registrazioni.

La Home mostra sei filtri rapidi e due riepiloghi, **Da lavorare** e **Lavorate**, per le pratiche sintetiche assegnate all’operatore in testata. I filtri della Home sono dimostrativi. Nell’Elenco Pratiche, una riga **ABB** offre **Visualizza Pratica** e **Monitoraggio Pratica**. Il fumetto delle pratiche ABB sintetiche mostra un motivo di esempio. [Confronto con PEF 3.0](../docs/registrazione-pef-2026-11-26.md#confronto-con-lemulatore)

Premi **F2** per selezionare una pratica e una schermata, aprire la finestra di cattura nativa da 842 × 617 pixel o scaricare il suo **dati.csv**. I tasti **1–9** richiamano i fotogrammi. **Apri Scheda Privati** apre l’app separata della pratica selezionata in una finestra da 1920 × 945 px all’indirizzo `/schede/SchedaPrivati/`. Nella registrazione l’accesso a Scheda Privati e a Nuova PEF avviene da due voci distinte di BSpace. Ogni pratica offre solo i tooltip per cui esiste un valore. Per una prova ripetibile apri [una surroga](http://127.0.0.1:8765/?practice=sim-002#5), [una pratica CONSAP](http://127.0.0.1:8765/?practice=sim-005#7) o [due linee di credito](http://127.0.0.1:8765/?practice=sim-006#5). Tieni la pagina in primo piano sul monitor acquisito.

In **Note da Richiesta**, a scala nativa, la nota parte compatta e ha uno scorrimento interno. Attiva il titolo **Nota della richiesta** con un clic o da tastiera per espandere il testo. Il carattere del campo è Arial a 12 px al 100% e segue lo zoom. La finestra `?capture=1` apre la nota già espansa. La cattura automatica del corpus HD nativo espande la nota prima di salvare il PNG. [Evidenza e verifica](../docs/registrazione-pef-2026-11-26.md)

**Pagine e stati.** Oltre alle nove schermate numerate l'emulatore riproduce, dalle registrazioni, la Home e il vero modulo **Ricerca Pratica**, la finestra «pratica già in lavorazione» (si apre con `?modal=1`, il vero innesco non è noto), la pagina PEF 2.0 **Gestione Documentale** con il visualizzatore PDF (documenti inventati), il navigatore con più gruppi aperti, **Recupero Segnalazioni**, i blocchi Decalage e Note alle Politiche Creditizie, **Note Delibere Precedenti** e la finestra «Avvertenza» (`Conferma` mostra la «Pagina logout PEF» e la scheda resta aperta, la X la chiude). **Elenco Soggetti** aperto dal gruppo Istruttoria del navigatore ha due colonne in più dopo Titolare effettivo, **CR Obbligatoria** («SI», vuota per un cointestatario) e **CR Presente** (pallino verde), come nel video, in uno screenshot di addestramento dell'archivio e in una pagina reale del 26/11/2026; aperto da Verifica Preliminare, e quindi anche nella schermata 4, ne ha otto. Il gruppo **Richiesta** del navigatore, la voce **Modulistica** e i pulsanti **Aggiungi Fido** e **Aggiungi Omnibus** di Gestione Fidi e Garanzie compaiono solo per le pratiche non nate nel BStore, cioè con codice BMS o BMM in elenco, e mai per BMB, come in 15 pratiche contro 19 dell'archivio e dei video ([guida, sezione 2.8](../docs/guida-pef.md)); in lavorazione i pulsanti sono attivi, in visualizzazione grigi. In modalità nativa ci sono i tempi di caricamento visti nei video (apertura di una pratica circa 7,4 secondi, Home 1,1 secondi, attese di 1,5 e 3 secondi nelle pagine interne, 4 secondi di pagina vuota prima della Scheda Privati, che è un'ipotesi); `?loading=off` e `?capture=1` li saltano. Le colonne della lista seguono il contenuto (etichetta o testo più circa 25 pixel) e un nome lungo è tagliato con i puntini; una riga APP o ABB aggiunge una casella di selezione. Il contenuto delle pagine nuove (valori di Recupero Segnalazioni, righe di Decalage, documenti) è inventato in modo deterministico dalla pratica, e per le pratiche dell'archivio reale resta vuoto.

**Scala e ridimensionamento.** Come in produzione, nulla viene ingrandito quando la finestra cambia: il testo resta della stessa dimensione e cambia lo spazio. L'intestazione resta ancorata ai lati, le schede hanno larghezza fissa e la lista scorre in una barra interna. Nella pagina interna PEF 2.0 la pagina è larga 990 pixel CSS, allineata a sinistra, dentro un riquadro fluido, e sotto circa 1170 pixel compare la barra di scorrimento orizzontale. La regola viene dalla specifica ricavata dalle registrazioni (sezione 16: zoom 110%, 100%, 90% e un altro PC a circa 1600 pixel); non è stata osservata sotto 1164 pixel né con un trascinamento reale della finestra, e la Scheda Privati ha un layout fisso per 1903 pixel. Due scale: senza parametri l'emulatore usa la **scala nativa** (100%, come un operatore sul monitor), con `?capture=1` la **scala degli screenshot di riferimento** (110% su un desktop da 1280 pixel, 1,38 pixel CSS per pixel di riferimento). La finestra di cattura (F2 o **Apri finestra di cattura**) e le catture PNG usano la scala di riferimento a 842 × 617 pixel: solo lì i valori attesi per schermata del `dati.csv` coincidono con ciò che si vede. A scala nativa, in una finestra larga, la lista mostra più colonne di quelle elencate per schermata: per la simulazione dal vivo dell'edge-agent vale il consolidamento per pratica, non il `dati.csv` per fotogramma.

Il server rilegge l’archivio alle richieste successive. Ricarica la pagina dopo aver modificato il database. Puoi scegliere un altro archivio con `--db PERCORSO`. Per una copia offline, esporta l’HTML e aprilo con doppio clic. I valori attesi e le pratiche sono incorporati alla data di esportazione.

```bash
python bper-emulator/serve_bper_simulator.py --export Simulatore-BPER.html
```

Per generare PNG dal sito servono Node.js, Playwright e Chrome. Il comando scrive in una directory nuova e crea una sottocartella per pratica, con `screen N.png`, gli stati della Scheda Privati `scheda-privati-0K.png` (1920 × 945 pixel), il suo `dati.csv` nel formato dell’estrattore e un `manifest.json` con pratica, ruolo e generatore, così chi usa le catture può filtrarle per ruolo. Usa `--all` per l’intero catalogo. Questo esempio esegue anche il batch sulla sola surroga in PowerShell, con il provider configurato come per la normale CLI.

```powershell
node bper-emulator/capture_bper_dataset.cjs --html Simulatore-BPER.html --out catture --practice sim-002,sim-005
$env:INPUT_DIR = (Resolve-Path catture/sim-002).Path
python main.py
```

Il CSV valuta i campi osservabili per schermata. Per i fidi scalari usa la prima riga anche in presenza di una seconda linea. La Scheda Privati ha stati propri (`scheda-privati-01`, `-02`, ...) con righe nello stesso `dati.csv`, accanto ai nove stati numerati. Gli stati dal secondo in poi sono la pagina scorsa fino in fondo, a 662 pixel più 90 per ogni riga delle Uscite, così il riquadro del nucleo familiare e la casella della nota restano al loro posto; un campo del datore di lavoro che le righe spingono fuori dalla vista esce dai valori attesi di quegli stati. La pagina imposta `data-ready` solo se ha raggiunto lo scorrimento chiesto con `?scroll=` e `?noteScroll=`, altrimenti scrive `data-scroll-mismatch`. L’opzione esplicita `--include-reference` aggiunge la pratica originale e i suoi ritagli, insieme alla Scheda Privati del cliente reale della pratica 52062600, alla versione servita o esportata, e richiede Pillow. Senza l’opzione, nessun dato del cliente reale è servito né esportato.

Le 33 pratiche reali dell'archivio `data/dataset` entrano nel catalogo solo con `--include-archive` (con il ruolo di `pratiche.csv`, mostrato tra parentesi quadre nella console), e quelle di test solo con anche `--include-test`, perché l'ADR 0027 le tiene chiuse fino a un candidato congelato. La cattura rifiuta una pratica di test senza `--include-test`, e ogni cartella di cattura ha un `manifest.json` con il ruolo. Delle pratiche reali si mostrano solo i valori autorati: i campi non dichiarati restano vuoti, e una pratica senza righe di Scheda Privati non ha la scheda. Per ogni pratica `/api/truth-practice/<chiave>.csv`, il link «Scarica verità pratica» e `practice-truth.csv` nelle catture danno la verità consolidata dei campi, che è il riferimento giusto per la simulazione dal vivo dell'edge-agent (una riga per pratica). Il controllo `node bper-emulator/audit_truth.cjs --html FILE --all` confronta in Chrome quello che ogni stato mostra con le righe di verità, in entrambe le direzioni: deve dare 0 violazioni.

Esegui `python bper-emulator/measure_fidelity.py --out CARTELLA [--classify]` per le nove schermate e `python bper-emulator/measure_scheda.py --out CARTELLA` per la Scheda Privati. I due comandi confrontano i render del simulatore e gli screenshot originali. Servono Chrome o Edge (`CHROME_PATH`). Gli script `measure_video_pages.py`, `measure_documents.py`, `measure_pef_pages.py`, `measure_loading.py` e `measure_list_font.cjs` confrontano i render con i fotogrammi delle registrazioni. I test del browser in `tests/browser/` richiedono Playwright (`PLAYWRIGHT_MODULE`).

Con `--classify` servono i pesi DINOv3 locali. La misura confronta l’etichetta del classificatore a 448 px con la singola vista attesa sul render nativo del simulatore. I file `composed_*.png` servono all’ispezione visiva. Per valutare lo scatto automatico su finestra o monitor seguire la [guida al riconoscimento](../docs/riconoscimento-schermo-intero.md).

Restano da verificare la Scheda Privati dei pensionati, le mensilità di un autonomo socio d’impresa, il contenuto attuale di diverse pagine del Navigatore, i dettagli del layout PEF 2.0 a larghezze ridotte e i caratteri dei singoli elementi ancora da misurare. La prova a 400 × 642 del 26/11/2026 riguarda invece l’Elenco Pratiche di PEF 3.0. [Questioni aperte nella guida](../docs/guida-pef.md#9-cosa-non-sappiamo)

## Esercizi PEF aggiuntivi

La ricerca ordinaria apre i numeri `89000001`–`89000288`. Per provare la modifica di fidi e garanzie usare `/?percorso=p4&caso=pef-053&guida=1`. F3 apre la guida del catalogo selezionato. Il percorso `mutui-…` mantiene i suoi 366 casi e il passaggio a Q-Task. Le 288 pratiche `pef-…` hanno una sessione indipendente. Parere e delibera sono simulazioni facoltative esterne al data entry. Le catture restano separate. Vedere [ADR 0075](../docs/adr/0075-catalogo-mutui.md#adr-0078).
