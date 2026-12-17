# Le 366 pratiche del simulatore mutui

[Indice per operatore](../data/processo-mutui/catalogo.csv) · [Dati e soluzioni](../data/processo-mutui/casi.jsonl) · [Distribuzioni e impronta](../data/processo-mutui/copertura.json) · [Processo](processo-mutui.md)

Il [report finale della revisione delle 366 pratiche (PDF)](report-finale-mutui-5ab4ea8.pdf) raccoglie gli esiti delle verifiche, le anomalie e le azioni proposte per la versione del 17 dicembre 2026 (`5ab4ea8`).

## Trovare una pratica

Avvia `python bper-emulator/serve_bper_simulator.py` dalla radice e apri [Ricerca incarichi](http://127.0.0.1:8765/?percorso=qsearch&caso=mutui-001&guida=1). La guida si apre anche con **F3**, oppure **F4** nel terminale FICS.

- Filtra il selettore per numero, NDG principale, nome, prodotto, canale, intermediario, esito o codice di anomalia. Scegli la pratica. **Traccia e risultato atteso** espone passaggi, eccezioni e campi con fonte, destinazione e valore.
- Per cercare da Q-Task, ad esempio, digita `7810366`. Azzera eventuali filtri di stato e macrofase e includi l’archivio. Nella Ricerca Pratica PEF del percorso mutui usa `88000366`. Il [CSV](../data/processo-mutui/catalogo.csv) è in UTF-8 con separatore punto e virgola. Importa le chiavi come testo.
- Per controllare una surroga apri [mutui-061](http://127.0.0.1:8765/?percorso=matrix&caso=mutui-061&guida=1). Confronta il residuo al centesimo con il capitale nella matrice e in FICS. Per la sola valutazione reddituale prova il voucher [mutui-063](http://127.0.0.1:8765/?percorso=qcase&caso=mutui-063&guida=1), privo di immobile e ipoteca.
- Il cambio di pratica conserva nella pagina i dati e le bozze per caso. **Ripristina caso** ricrea la copia corrente. Il ricaricamento azzera tutte le copie. Le modifiche in Q-Task possono divergere dai documenti consultati. La guida conserva sempre la soluzione iniziale. Il [percorso di chiusura](../bper-emulator/README.md) richiede nota, matrice aggiornata, allegato e attributo coerente.

### Varianti della sessione

In **Variante di esercitazione** scegli uno dei quattro scenari del [registro operativo](../data/processo-mutui/registro.html). Le varianti conservano dati e bozze separati dagli esercizi di origine. La [guida](processo-operativo-data-entry.md) descrive condizioni e recuperi.

| Variante | Caso base | Cosa verificare |
|---|---|---|
| `mutui-bm-check` | 067 | BStore con BM, valutazione del documento obbligatorio mancante |
| `mutui-att-review` | 139 | ATT / IST con Fidi bloccati, Q-Task in Compilazione PEF |
| `mutui-abb-review` | 055 | ABB / IST con Q-Task in Attesa delibera |
| `mutui-pef-only` | 064 | Consultazione PEF senza incarico Q-Task |

Le 78 pratiche della Home PEF e di SQLite per l’OCR restano separate. La versione precedente del percorso mutui comprendeva 12 esempi ripetuti su quattro gruppi di anagrafiche. I primi 48 identificativi mantengono famiglia, stato di ingresso e ripartizione delle catture. I dati correnti sono rigenerati. Per esempio, nella 009 il preventivo lavori sale da 31.000 a 148.400 euro per giustificare la richiesta di 106.000 euro. Le 800 immagini storiche restano quelle acquisite a suo tempo. Le altre 318 pratiche sono esercizi e rimangono fuori dal campionamento per i modelli.

## Dai riscontri alla copertura

Il confronto usa [indice e registrazioni V01–V12](../data/recordings-index/video.csv), [catalogo delle osservazioni](../data/recordings-index/catalogo-unificato.json), [processo e audit](processo-mutui.md) e [grafo](../data/processo-mutui/grafo.json). Gli SHA-256 dei dodici originali sono stati riscontrati con l’indice. La verifica diretta ha riguardato fotogrammi campione. Per le spiegazioni a voce e gli intervalli estesi si è usata la documentazione del processo. I tempi in tabella sono minuti e secondi dall’inizio del video.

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

## Riprodurre gli audit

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

## Leggere una riga di casi.jsonl

- La radice contiene identificativi e dati PEF, soggetti, fidi, garanzie e nota. `flow` contiene le fonti economiche, le persone, i rapporti, i documenti, gli immobili e i valori iniziali di Q-Task. I dati personali provengono da componenti inventati. Per i recapiti si usa `example.invalid`. Il controllo confronta nomi completi e NDG con l’archivio locale. Restano i codici di catalogo e i riferimenti istituzionali.
- `exercise.initial` registra le chiavi e gli stati di partenza. `route` e `actions` descrivono il percorso consigliato. Un’azione `F3 · nodo` indica l’apertura tramite guida di un’altra vista. Nel terminale si usa F4. Queste aperture non eseguono transizioni. La traccia PEF usa Visualizza. La scelta facoltativa Avvia Lavorazione porta invece ATT a LAV.
- `fields` registra per ciascuna chiave applicabile le fonti da confrontare, la destinazione e il valore da riportare. Le liste seguono l’ordine dei soggetti fisici o delle unità. Il catalogo comprende 100 percorsi distinti e 109 chiavi di trascrizione. Il manifesto conta una volta per pratica ciascuna chiave utilizzata. `anomalies` registra il conflitto, il confronto atteso, l’azione e il tempo video. `exceptions` conserva le carenze documentali.
- `expected` riporta risultato, azione, stati, possibilità di avanzamento, attributo e i 29 campi della matrice `ma_01…ma_29`. Il report mostra anche i soggetti e gli immobili ulteriori.

Gli importi interni sono interi in centesimi, le durate in mesi e i tassi, lo spread, l’imposta percentuale e il rapporto rata/reddito in punti base. `coverage` e `mortgagePct` sono percentuali intere. La rata mensile a regime usa l’ammortamento francese sul capitale al TAN iniziale per i mesi al netto del preammortamento. Le rate ancora attive e la spesa d’incasso entrano nel rapporto con il reddito mensile di richiedente ed eventuale cointestatario. Il Fondo e i garanti non contribuiscono a tale reddito. Per una surroga il capitale è il residuo da estinguere. Per gli impegni ancora attivi il debito residuo è il valore attuale delle rate rimanenti. Nella 059 la vecchia ipoteca di primo grado rimane tra le garanzie in essere, separata dalla nuova di secondo grado. Per un SAL il valore finale simulato somma stima attuale e lavori. Indici, spread, soglie di età e sostenibilità sono ipotesi didattiche. Non rappresentano un preventivo, un piano prospettico dei tassi o una delibera.

## Riprodurre e verificare

Dalla radice del repository con Python 3.12, il comando senza opzioni rigenera i tre file in memoria e fallisce anche per una sola differenza di byte. L’opzione `--write` sostituisce i file dopo i controlli. Riavvia il server dopo una pubblicazione perché il contenuto HTTP è tenuto in memoria.

```bash
python bper-emulator/mutui_check.py
python bper-emulator/mutui_check.py --write
python bper-emulator/mutui_check.py --seed prova --out work/mutui-prova --write
python bper-emulator/mutui_check.py --seed prova --out work/mutui-prova
```

Il [generatore](../bper-emulator/mutui.py) usa una sequenza separata per versione, seme e progressivo. Il seme pubblicato è `bper-mutui-2026-12`. Una variante richiede un’altra directory. Il [piano](../bper-emulator/mutui_plan.py) collega fonti e destinazioni al grafo. Il [controllo](../bper-emulator/mutui_check.py) verifica identità, legami, totali, sostenibilità, documenti, campi, percorsi, esiti e soglie di varietà. Un’anomalia ammette la sola differenza descritta per quel caso.

I [test Python](../tests/test_mutui_catalog.py) includono alterazioni deliberate dei dati e semi alternativi. I [test del browser](../tests/browser/bper_mutui.cjs) confrontano le matrici visualizzate delle 366 pratiche con le soluzioni e provano su casi mirati ricerche, modifiche, passaggi e allegati. Le immagini del lotto di addestramento restano soggette ai [controlli dedicati](../tests/test_mutui_workbench.py).
