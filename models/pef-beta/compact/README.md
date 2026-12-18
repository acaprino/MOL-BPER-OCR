# Verifica della testa DINOv3 sulle finestre PEF piccole

**Aggiornamento del 18 dicembre 2026.** La [verifica sulle finestre medie e grandi](#conservazione-delle-finestre-medie-e-grandi) documenta il recupero dei pannelli laterali e la seconda lettura sperimentale. Restano in uso i pesi distribuiti.

**Decisione su `e05acf3`.** La [candidata](screen-head-patch.json) resta separata dagli asset del client. In validazione guadagna sette pagine, ma ne perde due che la testa distribuita accetta correttamente. Entrambe mostrano un riquadro riconoscibile e superano la soglia. La testa assegna il contenuto alla classe PEF fuori catalogo. Il vincolo di conservare ogni acquisizione valida impedisce la promozione.

## P0 · Soglia e riconoscimento

Nella versione `d6da08f`, il più piccolo contenuto utile occupava il 45,2% del monitor nell’addestramento e il 48,5% in validazione. Queste percentuali sono misure di superficie. La soglia del classificatore si applica invece alla quota di patch attribuite a PEF. Il monitor viene portato a 512 pixel di larghezza e diviso in patch da 16 pixel.

Il [confronto a pesi invariati](diagnosis.json) usa le 15 finestre piccole e tutti i 64 negativi del [lotto precedente](../../../data/pef-beta/capture-probe/manifest.jsonl). Le quindici pagine ricevono dal 31,1% al 34,7% dei voti. Si modifica solo la quota minima in memoria, conservando identici i token DINOv3 e i controlli finali del client.

| Quota minima sulla candidata precedente | Pagine complete e corrette | Mancate | Falsi scatti dopo i controlli |
|---|---:|---:|---:|
| 45,34% della candidata | 0/15 | 15 | 0/64 |
| 16,28% della distribuita | 8/15 | 7 | 0/64 |
| Quasi nulla, 10⁻⁸ | 8/15 | 7 | 0/64 |

In ciascuna prova il classificatore propone otto scatti sui negativi, poi respinti dai controlli. Con la soglia ridotta recupera sette viste dei fidi e una nota espansa. Quattro schermate di Elenco, due di Soggetti e una nota restano nella classe `pef_altra`. Il confronto diagnostico non determina la soglia nuova.

## P1 · Immagini e isolamento

Il [piano](../../../bper-emulator/desktop/plan.py) genera 360 schermate di addestramento e 60 di validazione. Per ciascuna delle sei classi aggiunge rispettivamente 60 e 10 schermate. Il browser disegna ogni pagina alla dimensione prevista. Il [catalogo](../../../data/desktop-multiapp/README.md) riporta i campi visibili, le geometrie e i motivi di esclusione. Tra i nuovi positivi ci sono 198 finestre di addestramento e 33 di validazione sotto il 45%. Gli esempi di altri applicativi servono all’astensione della testa PEF.

L’unico ingresso del trainer è [examples.jsonl](../../../data/desktop-multiapp/examples.jsonl). Le prime 3.485 righe conservano l’impronta precedente. Il fit usa 2.301 immagini e la validazione 832, con pratiche separate. Il controllo interno di 772 immagini e le raccolte storiche e di robustezza restano esclusi. Le nuove scene di prova non entrano nella selezione.

## P2 · Selezione

Con il backbone ViT-S/16 congelato sono state addestrate tre inizializzazioni della sola testa sulle patch, con uno strato nascosto di 512 unità e 12 epoche. Si riutilizzano i token precedenti verificando la proiezione, l’ordine, le griglie e le etichette delle patch. Le 420 immagini aggiuntive sono state elaborate dal backbone locale. Il campione di patch è fissato con seme zero. Le soglie sono stimate solo sulle classi di validazione con la funzione ordinaria `tune_threshold`.

La [validazione](validation.json) confronta ogni fotogramma dopo i controlli di geometria e scheda. Si ordinano le prove per regressioni puntuali, esiti non sicuri, mancate acquisizioni sui formati obbligatori e mancate acquisizioni totali. Le regressioni includono la perdita di una pagina valida, un nuovo errore e la variazione della pagina assegnata a uno scatto già errato.

| Testa | Soglia | Corrette e complete su 290 | Errate | Mancate | Ritagli non conformi | Falsi scatti su 542 | Regressioni |
|---|---:|---:|---:|---:|---:|---:|---:|
| Distribuita | 16,28% | 278 | 1 | 11 | 0 | 52 | — |
| **Seme 0** | **16,77%** | **283** | **0** | **7** | **0** | **12** | **3** |
| Seme 1 | 16,12% | 281 | 0 | 8 | 1 | 12 | 5 |
| Seme 2 | 16,93% | 282 | 0 | 8 | 0 | 12 | 4 |

Sulle 772 immagini originarie, le pagine corrette passano da 240 a 245 su 250. Sulle 60 aggiunte entrambe le teste acquisiscono correttamente 38 pagine su 40, ma le due perse sono diverse. Fra le 33 finestre piccole il totale è 31/33 per entrambe. Il riferimento 1912 × 1012 rimane a 4/4 e il gruppo delle massimizzate sale da 121 a 123 su 123.

| Schermata di validazione | Esito da esaminare |
|---|---|
| [004855 · Elenco con tooltip](../../../data/desktop-multiapp/immagini/desktop-004855.png) | La candidata perde un Elenco valido. Quota di voto 22,74%, sopra soglia. |
| [004868 · Gestione fidi](../../../data/desktop-multiapp/immagini/desktop-004868.png) | La candidata perde una pagina valida. Quota di voto 35,34%, sopra soglia. |
| [001768 · Delibere](../../../data/desktop-multiapp/immagini/desktop-001768.png) | Entrambe scattano su una pagina da ignorare. La distribuita indica Note e la candidata Soggetti. |

I 12 falsi scatti della candidata si concentrano su causale e delibere (tre ciascuna), elenco vuoto, menu e avviso (due ciascuno). Cinque delle sette mancate acquisizioni sono finestre affiancate. Le due rimanenti sono le finestre libere della tabella.

## Verifica con pesi e soglia fissati

L’impronta SHA-256 della candidata, controllata prima e dopo le prove, è `256395357de538248462a16276a5b53f963b696702026855a3c520d732a526fe`. Il [rapporto per gruppo e per eccezione](assessment.json) separa l’uscita della testa dal controllo del ritaglio. Le colonne delle pagine corrette richiedono anche l’inclusione del contenuto completo. Un falso scatto è una pagina da ignorare ammessa dal client. I due ingressi riproducono gli stessi monitor e non si sommano.

| Lotto | Ingresso | Distribuita, corrette | Candidata, corrette | Falsi scatti distribuita → candidata | Acquisizioni valide perdute |
|---|---|---:|---:|---:|---:|
| [111 precedenti](../../../data/pef-beta/desktop/manifest.jsonl) | Monitor | 57/63 | 63/63 | 0 → 0 su 48 | 0 |
| 111 precedenti | Finestra | 61/63 | 62/63 | 2 → 0 su 48 | 0 |
| [125 della diagnosi](../../../data/pef-beta/capture-probe/manifest.jsonl) | Monitor | 56/61 | 59/61 | 0 → 0 su 64 | 2 |
| 125 della diagnosi | Finestra | 60/61 | 60/61 | 4 → 0 su 64 | 0 |
| [100 inedite](../../../data/pef-beta/compact-probe/manifest.jsonl) | Monitor | 43/52 | 42/52 | 0 → 0 su 48 | 2 |
| 100 inedite | Finestra | 51/52 | 52/52 | 3 → 0 su 48 | 0 |

Il riferimento 1912 × 1012 rimane interamente corretto per entrambe le teste su entrambi gli ingressi, rispettivamente 10/10, 9/9 e 8/8. Su monitor intero le massimizzate della candidata raggiungono 39/39, 32/32 e 16/16. Per le finestre piccole il confronto richiede maggiore attenzione.

- Sul lotto della diagnosi, la candidata precedente raggiungeva 45/61 con 0/15 finestre piccole. La nuova raggiunge 59/61 e 13/15. La distribuita resta a 15/15 sulle piccole. Le due perdite sono [Elenco](../../../data/pef-beta/capture-probe/verifica-pef-05-p1.png) e [scorrimento alla data](../../../data/pef-beta/capture-probe/verifica-pef-05-p2.png) della stessa pratica.
- Sui due lotti precedenti, con la sola finestra disponibile, la candidata scambia Soggetti per Note su `holdout-probe-13-p4` e `verifica-pef-08-p4`. La distribuita si astiene su entrambi. Questi sono errori di pagina anche se la colonna delle acquisizioni valide perdute vale zero.

### Sei pratiche inedite

Con il monitor intero la testa candidata riconosce 50 delle 52 pagine prima dei controlli. Otto pagine della stessa pratica con pannello laterale sono giudicate parziali dal localizzatore, con entrambe le teste. Nell’[Elenco con pannello](../../../data/pef-beta/compact-probe/compact-pef-03-p1.png) il rettangolo stimato comincia a quota 157 px e termina a 1164 px. Con i soli pixel della finestra il client ammette tutte e otto le pagine.

Sulle 28 finestre piccole la distribuita ottiene 27 corrette e una errata. La candidata ottiene 26 corrette e due mancate. Recupera [Soggetti](../../../data/pef-beta/compact-probe/compact-pef-06-p4.png), che la distribuita interpreta come Note. Perde invece [Elenco](../../../data/pef-beta/compact-probe/compact-pef-05-p1.png) e [data](../../../data/pef-beta/compact-probe/compact-pef-05-p2.png). In entrambi i casi la quota è 40,28% e prevale la classe PEF fuori catalogo. Con la sola finestra la candidata raggiunge 28/28. In questa modalità la distribuita produce un ritaglio non conforme della nota espansa e tre scatti su finestre coperte.

Le schermate di una stessa pratica condividono geometria e contenuti. Le otto mancate acquisizioni con pannello laterale descrivono un’unica configurazione. Il campione non stima la frequenza dei difetti sul posto di lavoro. Per la prossima iterazione vanno separati il controllo dei bordi del pannello e l’addestramento sulle viste di Elenco piccole, soprattutto con la data e i tooltip. Ogni modifica richiede una nuova prova indipendente con altre pratiche.

## Riproduzione

Usare la [revisione con dati e trainer](https://github.com/acaprino/MOL-BPER-OCR/commit/74795750ba2c1d31b161c1d7bb18e893998535af) con i pesi DINOv3 locali e Python 3.12. I comandi partono dalla radice. Usare directory nuove per evitare di confondere cache di versioni diverse. Il primo comando rigenera i token da zero. La soglia è salvata nel file della testa.

```sh
python -m tools.train_screen_head embed --corpus data/desktop-multiapp --extraneous data/desktop-multiapp --out outputs/compact-tokens
python -m tools.train_pef_patch --embeddings outputs/compact-tokens --out outputs/compact-fit
python -m tools.capture_gate --candidate outputs/compact-fit/screen-head-patch.json --mode heads --source holdout --out outputs/holdout.json
python -m tools.capture_gate --candidate outputs/compact-fit/screen-head-patch.json --mode heads --source fresh --fresh data/pef-beta/capture-probe --out outputs/previous-probe.json
python -m tools.capture_gate --candidate outputs/compact-fit/screen-head-patch.json --mode heads --source fresh --fresh data/pef-beta/compact-probe --out outputs/compact-probe.json
```

Per ripetere la sola misura si può sostituire il valore di `--candidate` con `models/pef-beta/compact/screen-head-patch.json`. Il comando `heads` registra misure e confronti. L’esito del processo da solo non certifica la promozione. Per la prova di soglia si legge la testa precedente `models/pef-beta/screen-head-patch.json` e si usa `dataclasses.replace` sul solo attributo `min_share`, con i tre valori di [diagnosis.json](diagnosis.json). Il confronto interessa i positivi sotto 0,45 di superficie e tutti i negativi della prova da 125 monitor.

Per riprodurre le 100 immagini in una cartella separata si usa `python bper-emulator/desktop/capture_probe.py --compact-check --out outputs/compact-probe`. Quando la data è già visibile nell’Elenco massimizzato a 2560 pixel, lo scorrimento orizzontale darebbe lo stesso PNG. Il piano evita di conteggiarlo due volte. Rigenerare questi stessi casi non crea un nuovo test indipendente.

**Limiti.** Le immagini provengono dal simulatore. Le prove usano il modello reale su fotogrammi statici e i controlli condivisi dal client. Non includono una sessione Windows dal vivo, l’accodamento, la continuità fra pratiche o la lettura OCR completa. Nessuna modifica ai pesi di LiLT o del client, nessuna beta Windows prodotta.

## Conservazione delle finestre medie e grandi

**Esito del 18 dicembre 2026.** Sui 1.426 fotogrammi del monitor intero le modifiche conservano ogni pagina già acquisita correttamente e il suo ritaglio. I pesi in uso restano invariati. Il codice del client recupera 39 pagine con pannello laterale. Solo la [candidata sperimentale](screen-head-preserve.json) usa anche una seconda lettura per le finestre piccole. La prova non autorizza la sostituzione del modello distribuito.

### Risultati sul monitor intero

Il [confronto per fotogramma](preservation.json) usa come punto di partenza [`e05acf3`](https://github.com/acaprino/MOL-BPER-OCR/commit/e05acf3e0982ecadffdccdb05f4362c1bdd807db). Ogni coppia confronta gli stessi pixel e le stesse etichette con la versione precedente della rispettiva testa. Una pagina vale come corretta solo se il ritaglio include tutto il contenuto atteso. Le fasce si riferiscono alla superficie annotata della pagina rispetto al monitor.

| Pagine da acquisire | Totale | Pesi distribuiti, prima → dopo | Candidata, prima → dopo |
|---|---:|---:|---:|
| Riferimento 1912 × 1012 | 44 | 44 → 44 | 44 → 44 |
| Massimizzate | 236 | 228 → 228 | 236 → 236 |
| Con pannello laterale | 66 | 21 → 60 | 27 → 66 |
| Grandi, almeno 75% | 394 | 341 → 380 | 355 → 394 |
| Medie, da 45% a meno del 75% | 85 | 78 → 78 | 80 → 80 |
| Piccole, meno del 45% | 116 | 113 → 113 | 110 → 116 |
| Di cui Elenco piccolo | 36 | 35 → 35 | 31 → 36 |
| **Totale delle tre fasce** | **595** | **532 → 571** | **545 → 590** |

Riferimento, massimizzate e pannello sono controlli trasversali. Le 236 massimizzate comprendono il riferimento. Tra gli altri 831 fotogrammi da ignorare, i falsi scatti scendono da 80 a 44 con i pesi distribuiti e da 34 a 9 con la candidata. Sui 595 positivi restano rispettivamente due pagine errate e 22 mancate, zero errate e cinque mancate. La seconda lettura non ha modificato la classificazione di alcun fotogramma con area annotata dal 45% in su.

| Origine dei fotogrammi | Positivi / negativi | Distribuita dopo, corrette / falsi | Candidata dopo, corrette / falsi |
|---|---:|---:|---:|
| Validazione desktop-multiapp | 290 / 542 | 278 / 44 | 285 / 9 |
| [111 precedenti](../../../data/pef-beta/desktop/manifest.jsonl), [125 della diagnosi](../../../data/pef-beta/capture-probe/manifest.jsonl), [100 della prova precedente](../../../data/pef-beta/compact-probe/manifest.jsonl) | 176 / 160 | 164 / 0 | 176 / 0 |
| [167 di conservazione](../../../data/pef-beta/preserve-probe/manifest.jsonl), [67 di conferma](../../../data/pef-beta/confirm-probe/manifest.jsonl), [24 con pannello](../../../data/pef-beta/panel-probe/manifest.jsonl) | 129 / 129 | 129 / 0 | 129 / 0 |

I 258 nuovi fotogrammi coprono 20 pratiche sintetiche estranee all’addestramento. Gli errori osservati in questi tre lotti hanno guidato le correzioni al client, anche sul lotto denominato «conferma». Servono a verificare le regressioni. I fotogrammi di una pratica condividono impostazioni e contenuti.

**Controllo finale separato.** Dopo aver fissato codice e pesi, su [altre quattro pratiche](../../../data/pef-beta/list-probe/manifest.jsonl) entrambe le teste acquisiscono gli otto Elenchi validi, prima e dopo lo scorrimento, e scartano gli otto con menu aperto o senza risultati. Prima entrambe ne acquisivano sei correttamente, con sei falsi scatti per la distribuita e tre per la candidata. I 16 monitor sono esclusi dai totali precedenti. Coprono riferimento, finestra media, pannello e finestra piccola, solo per Elenco.

### Quale modifica produce il recupero

- **Client con i pesi attuali.** Il [localizzatore](../../../src/edge-agent/window_finder.py) riprova dopo il rifiuto ordinario per un solo lato tagliato. Il divisore deve congiungere la barra comune e il fondo della pagina, con una separazione visibile dalla barra delle applicazioni. Su [compact-pef-03](../../../data/pef-beta/compact-probe/compact-pef-03-p1.png) il bordo superiore torna da 157 a 78 px e si recuperano tutte le otto pagine. Il [controllo dell’Elenco](../../../src/edge-agent/list_visibility.py) può solo fermare uno scatto. Richiede evidenza visiva di due tabelle vuote, del menu delle azioni oppure di un nome troncato nella vista iniziale. La data dopo lo scorrimento e il dettaglio al passaggio del mouse restano acquisibili.
- **Candidata a pesi per patch invariati.** Con le sole modifiche del client passa da 545 a 584 su 595. La [lettura aggiuntiva](../../../tools/train_compact_readout.py) recupera altre sei pagine piccole, cinque Elenchi e una Gestione fidi. Sono compresi [Elenco](../../../data/pef-beta/compact-probe/compact-pef-05-p1.png) e [data](../../../data/pef-beta/compact-probe/compact-pef-05-p2.png) su cui la candidata precedente si asteneva. Propone anche due Elenchi vuoti nei 1.426 monitor e uno nel controllo separato. Il client li blocca tutti e tre.
- **Limite della seconda lettura.** La prima decisione deve aver riconosciuto l’applicazione senza indicare una pagina. Sia la quota di patch del processo sia l’area stimata devono essere inferiori al 45%. Una seconda scelta univoca deve trovare conferma nel punteggio lineare, almeno 0,55 per una sola classe. L’area stimata può differire da quella annotata. La soglia generale resta invariata. Si riusano i token dello stesso passaggio DINOv3.
- **Addestramento.** Su 2.301 immagini di addestramento in `examples.jsonl`, la testa di partenza ha individuato 274 riquadri piccoli, 54 Elenchi, 49 Gestioni fidi e 171 esempi delle altre classi. La regressione lineare usa la media dei token del processo e una penalizzazione pari a 0,1 volte la norma quadratica media dei vettori centrati. La scelta dei parametri usa la validazione. Controllo, robustezza e lotti di prova restano esclusi.

### Perché la candidata resta separata

Su monitor intero restano cinque finestre affiancate medie mancate in validazione, quattro per visibilità parziale e una per mancato riconoscimento. La candidata produce nove falsi scatti su tre causali, tre viste di Delibere, un menu e due avvisi. Su `desktop-001768` entrambe le teste scattano erroneamente su Delibere. Passando dai pesi distribuiti alla candidata la pagina assegnata cambia da Note a Soggetti. Il confronto diretto fra le teste segnala questa differenza.

**Ingresso con sola finestra.** Sugli stessi 594 casi esterni alla validazione, con il rettangolo di finestra simulato, i pesi distribuiti ottengono 300/305 e 19 falsi su 289. La candidata ottiene 303/305 e zero falsi su 289. Scambia ancora Soggetti per Note su `holdout-probe-13-p4` e `verifica-pef-08-p4`, dove la distribuita si astiene. Rispetto alla propria versione precedente ciascuna testa conserva ogni ritaglio valido. Confrontando invece le due teste fra loro, quattro ritagli validi differiscono su questo ingresso. I due ingressi vanno valutati separatamente.

**Client.** Su dieci fotogrammi di `confirm-pef-03` con sessione a tutto schermo simulata e sei di `edge-pef-04` con monitor intero, `BPERCaptureWorker` conferma le otto acquisizioni e gli otto rifiuti previsti per ciascuna testa. Tre letture della stessa immagine con orologio simulato controllano l’accodamento senza duplicati. Immagini, geometria di sistema e coda sono simulate. Restano da verificare su Windows la sessione remota reale, la compressione, il ridimensionamento e il percorso completo fino a OCR e LiLT.

### Come ripetere il confronto

Usare Python 3.12 con i pesi locali e i token ottenuti al passo `embed` della [riproduzione precedente](#riproduzione). Per il solo confronto sono già disponibili entrambe le candidate. Il file `screen-head-preserve.json` ha SHA-256 `d94e4d3a3cd8571d83b7a0fd4307cc7ee2822d92c91f6664c56f4bfc6fd5cc1c`. L’impronta dell’asset del client rimane `7f0730d588894d73c85f23250c039f64ee02625989402afbab2cfd4fcf76bb24`.

```sh
python -m tools.train_compact_readout --embeddings outputs/compact-tokens --out outputs/new-fit/screen-head-preserve.json
```

Per confrontare due revisioni, usare due copie del repository e lo stesso percorso assoluto dei PNG. Dalla radice della copia aggiornata, impostare `OLD` sulla copia di `e05acf3`. Entrambe devono avere accesso al backbone DINOv3.

```sh
PROBE="$PWD/data/pef-beta/preserve-probe"
OUT="$PWD/outputs/paired"
(cd "$OLD" && python -m tools.capture_gate --candidate models/pef-beta/compact/screen-head-patch.json --mode heads --source fresh --fresh "$PROBE" --out "$OUT/before.json")
python -m tools.capture_gate --candidate models/pef-beta/compact/screen-head-preserve.json --mode heads --source fresh --fresh "$PROBE" --out "$OUT/after.json"
python -m tools.capture_preservation --before "$OUT/before.json" --after "$OUT/after.json" --out "$OUT/comparison.json"
```

Cambiare cartella di uscita a ogni prova. Ripetere per `capture-probe`, `compact-probe`, `confirm-probe` e `panel-probe`. Per `list-probe` specificare `--route monitor` in entrambe le misure. Per i 111 precedenti sostituire `--source fresh --fresh "$PROBE"` con `--source holdout`, per la validazione con `--source validation --route monitor`. Se si vogliono rigenerare i quattro nuovi lotti, eseguire separatamente `python bper-emulator/desktop/capture_probe.py --preserve-check --out outputs/preserve-probe` e le varianti con `--confirm-check`, `--panel-check` e `--list-check`, ciascuna in una cartella diversa. La misura pubblicata usa i PNG versionati.

Nel [rapporto dei confronti](preservation.json), `lots` distingue le 13 combinazioni di lotto e ingresso. `summary` raggruppa le osservazioni. `old_installed` e `installed` indicano i pesi del client prima e dopo le correzioni. `old_previous` e `previous` indicano la candidata originaria prima e dopo le sole modifiche del client. `candidate` aggiunge la seconda lettura. `preserved` richiede zero perdite, zero cambi di ritaglio valido e zero nuovi errori nel confronto temporale di ciascuna testa. `vs_installed` confronta invece le due teste sul client aggiornato. `supplemental_monitor` contiene la prova finale separata. La [decisione 0078](../../../docs/adr/0078-verifica-cattura-pef.md) mantiene distinti conservazione e rilascio.
