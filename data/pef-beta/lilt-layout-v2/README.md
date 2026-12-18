# Lettura dei campi PEF su finestre diverse

## Perimetro della verifica del 18 dicembre 2026

Il corpus comprende **2.803 PNG distinti** da 2.959 aperture di pagina, 40 pratiche sintetiche, 49 dimensioni in pixel e 51 configurazioni. Sono disponibili il riferimento a video e tempo, il nodo del grafo, la geometria e i valori visibili. Le immagini coprono le nove viste numerate di PEF e alcuni stati di confronto. Non coprono il resto del processo multiapplicativo.

Il gruppo di addestramento documenta tutte le **13 combinazioni di tipo, stato e fase** presenti nelle 25 osservazioni dell'Elenco. Il precedente adattamento ne documentava sei. Si aggiungono APP con fase vuota per BMB, BMS e BMM, le combinazioni BMS con LAV/PRO, LAV/DEL e SOS/IST, e BMM con LAV/IST. Il confronto riguarda la copertura dei dati. I pesi distribuiti sono invariati.

## P2 · Candidato LiLT

Il [confronto del candidato con P1](../../../models/pef-beta/lilt-layout-v2/README.md) registra 944 valori corretti su 949 nelle 125 schermate native, con 12 recuperi e zero perdite. Sulle 37 schermate di Gestione Fidi con i filtri del client il risultato resta 356 su 361. Le otto pratiche di test rimangono riservate.

Le [parole di addestramento](train/samples.jsonl.gz) provengono dai 1.211 PNG ammessi. Per la sola garanzia si riusano anche otto schermate p7 del precedente gruppo di addestramento. Gli [ingressi OCR del client](val/client-inputs.jsonl.gz) conservano righe, parole e dimensioni dopo il filtro di acquisizione. Il collegamento alla finestra nativa usa l’identificativo e l’impronta del PNG.

Il [gruppo di robustezza](robustness/manifest.jsonl) aggiunge cinque prove separate con le linee di `pef-1003-ATT` invertite. Questi PNG restano fuori dai 2.803 del corpus, dall’addestramento e dalla selezione del candidato.

## P1 · Lettura dei campi dopo la correzione

Sui **125 PNG di validazione** il lettore passa da 792 a **932 valori corretti su 949** (98,2%). Recupera 140 valori, conserva tutte le 792 letture corrette e mantiene la fase vuota nei sette elenchi APP. Restano cinque valori errati e dodici mancanti. Il numero F1 passa da 0 a **37 su 37**. Nel [riscontro attuale](val/probe-results.json) si possono consultare le singole letture, le perdite per finestra e le impronte del modello e delle [parole OCR](val/probe.jsonl.gz). Il riferimento è il [riscontro P0](val/baseline/probe-results.json).

La tabella distingue due misure. Le colonne sui PNG nativi comprendono 124 valori comuni delle viste selezionate. Le ultime due colonne riguardano il sottoinsieme Gestione Fidi dopo i filtri del client e i controlli sui tooltip. I due gruppi si sovrappongono e i risultati non si sommano.

| Finestra e zoom | PNG nativi P0 | PNG nativi P1 | Fidi con filtri P0 | Fidi con filtri P1 |
|---|---:|---:|---:|---:|
| 1912 × 1012 al 100% | 117/124 | 123/124 | 42/49 | 49/49 |
| 2560 × 1440 al 100% | 100/124 | 120/124 | 23/49 | 47/49 |
| 2880 × 1620 al 100% | 84/124 | 123/124 | 37/49 | 49/49 |
| 1912 × 1012 al 90% | 94/124 | 120/124 | 27/49 | 46/49 |
| 1912 × 1012 al 110% | 105/124 | 123/124 | 34/49 | 49/49 |

### Che cosa ha cambiato il risultato

- Tenendo ferme le parole e le assegnazioni di LiLT della prova P0, il nuovo decoder ricostruisce 874 valori su 949. Le intestazioni delimitano le colonne anche quando il pulsante del numero è alto quanto due righe di testo. La riga successiva resta separata e le sue date non diventano date di creazione. Nell'Elenco il codice del canale resta distinto dal pulsante di versione 2.0. Sul precedente campione di 48 pagine, il decoder produce le stesse risposte di prima, 375 valori corretti su 380.
- La rilettura cerca i caratteri blu sottolineati del primo pulsante, isola i tratti e usa OCRia-nano sul testo in grigio. Se manca il riquadro del rilevatore cerca l'inchiostro solo sotto l'intestazione isolata. Il codice deve essere leggibile. Una E non basta a ricavare F1. Su immagini larghe almeno 2800 pixel il limite del rilevatore sale da 2000 a 4096 durante la lettura. Questo può aumentare tempo e memoria richiesti. La latenza sul dispositivo operativo resta da misurare.
- Sui 37 PNG nativi di Gestione Fidi sono corretti tutti i 220 valori visibili nelle sei colonne della linea proposta. Mancano ancora otto descrizioni estese CONSAP DR BIS nella sola decodifica dei ruoli. Su tutte le viste, dodici dei diciassette errori residui si risolvono sostituendo i ruoli stimati con quelli di riferimento. Cinque hanno un disallineamento OCR. Sono indicazioni per il prossimo addestramento.

### Gestione Fidi con i filtri del client

Il [confronto per pagina e per campo](val/client-fidi.json) copre gli stessi 37 PNG delle viste 5–8, incluse le configurazioni aggiuntive. Applicare `preprocess_for_ocr` con i valori predefiniti e confrontare il lettore di `546da0e` con P1. La prova Linux ha eseguito separatamente OCR e inferenza LiLT, passando le parole e le coordinate originali fra i due ambienti. Per ogni lettura si controllano la pertinenza della pagina, il numero di pratica, l'attribuzione dei tooltip e i valori prodotti da `build_extraction_result`. Non sono stati usati i dati attesi per leggere le immagini.

Il risultato passa da 263 a **356 su 361**, con 93 recuperi e nessuna perdita. Il numero della pratica è corretto in 37 casi su 37, prima 36. Per i sei campi del fido si passa da 131 a 217 su 220. Il numero della linea passa da 0 a 37 su 37. Il controllo della garanzia recupera sei descrizioni estese leggendo il testo completo del tooltip, la descrizione breve e il fido sulla stessa riga. I due casi senza collegamento leggibile restano vuoti.

| Scostamento residuo | Esempio | Riscontro |
|---|---|---|
| Due descrizioni errate | [Vista 6 al 90%](val/pef-1025-LAV-p6-1912x1012-90.png) e [vista 7 al 90%](val/pef-1025-LAV-p7-1912x1012-90.png) | L'OCR aggiunge una cifra e legge `>=809%` al posto di `>=80%`. |
| Un tipo operazione errato | [Vista 6 a 2560](val/pef-1030-APP-p6-2560x1440-100.png) | L'OCR legge `Ativo` al posto di `Attivo`. |
| Due tooltip mancanti | [Vista 7 al 90%](val/pef-1025-LAV-p7-1912x1012-90.png) e [vista 7 a 2560](val/pef-1025-LAV-p7-2560x1440-100.png) | È visibile il testo `457 - CONSAP DR BIS`. Manca la conferma OCR di F1 accanto alla garanzia. |

In una prova aggiuntiva in Chromium sulla pratica sintetica `pef-1003-ATT`, invertire le due linee e lasciare F1 in seconda posizione. Provare nella prima F2, F3 e F10, poi una E e il pulsante vuoto. A 1912 × 1012 al 100% vengono letti i tre numeri e segnalati i due casi incerti, sia sui PNG nativi sia dopo i filtri. Rapporto e importo restano quelli della prima linea. Questi dieci controlli sono elencati in `stress` e sono esclusi dai conteggi di validazione.

Per controllare il passaggio fra gli ambienti, sono state ripetute otto letture con `OfflineExtractionPipeline.extract_from_image` e LiLT eseguito in un secondo processo locale. Le sei pagine del campione hanno confermato gli esiti per campo. Comprendono le viste 5–8, un rapporto su due righe a 2586 × 1349, il numero a 1280 × 1025 e la garanzia con collegamento illeggibile. Le altre due prove hanno confermato F10 e il pulsante vuoto da verificare.

Le prove misurano il lettore su pagine già inquadrate. Il test indipendente rimane riservato. Sono ancora da verificare la cattura sul desktop remoto, il consolidamento e il file Excel con il pacchetto Windows.

## P0 · Misura di partenza

Nel [riscontro iniziale](val/baseline/probe-results.json) la sezione `common` limita il confronto a 16 viste di otto pratiche sintetiche e agli stessi 124 valori visibili in tutte e cinque le configurazioni. Le configurazioni diverse dal riferimento cambiano una variabile per volta. Le due viste dell'Elenco che coincidono alle larghezze maggiori restano fuori dal confronto comune quando sono duplicati. La sezione `paired` riporta anche ogni confronto a due con il riferimento, che può avere un denominatore più ampio.

| Finestra nativa | Zoom della replica | Corretti | Errati | Mancanti | Accuratezza |
|---|---:|---:|---:|---:|---:|
| 1912 × 1012 | 100% | 117 | 5 | 2 | 94,4% |
| 2560 × 1440 | 100% | 100 | 18 | 6 | 80,6% |
| 2880 × 1620 | 100% | 84 | 27 | 13 | 67,7% |
| 1912 × 1012 | 90% | 94 | 21 | 9 | 75,8% |
| 1912 × 1012 | 110% | 105 | 13 | 6 | 84,7% |

Nelle 620 letture comuni, 101 dei 120 errori riguardano le viste 5–8 di Gestione Fidi. In particolare, delle 25 occorrenze del pulsante F1, venti producono E e cinque un campo mancante. È il risultato della replica attuale su Chromium Linux. Per verificare la resa nell'applicazione bancaria serve ripetere la prova sul dispositivo operativo.

Per distinguere le cause si mantengono le parole OCR e il decoder e si sostituiscono i ruoli stimati da LiLT con quelli ricavati dal DOM. Dei 120 errori, **72 si risolvono** in questa prova, **39** non hanno un allineamento esatto e univoco fra testo e coordinate e **9** persistono anche con i ruoli di riferimento. I 72 recuperi misurano il potenziale del cambio di ruoli. Il risultato di un addestramento va misurato separatamente. La priorità è rendere leggibile il numero del fido e controllare la separazione fra le colonne e fra le linee proposte e quelle in essere. Verificare anche la selezione delle intestazioni Tipo e Fase negli elenchi larghi.

La [prova congelata](val/baseline/probe.jsonl.gz) contiene le parole OCRia-nano e le etichette per il confronto. LiLT riceve solo le parole con le coordinate e la dimensione dell'immagine. Il risultato misura la ricostruzione dei campi con LiLT e decoder. Non include il controllo aggiuntivo della nota, il consolidamento di più letture o l'esportazione. In `extra_fields` sono elencati anche valori presenti fuori dal bersaglio della singola vista, per esempio il nome esteso del tipo nell'intestazione di dettaglio. Occorre verificarli separatamente prima di classificarli come invenzioni.

Il campione completo di validazione copre 125 PNG distinti e tutte le 32 chiavi. Includendo le finestre aggiuntive, il lettore ricostruisce 792 valori su 949, ne sbaglia 108 e ne omette 49. In sette elenchi APP conserva la fase vuota. Il numero di fido F1 manca sette volte e diventa E trenta volte, su 37 occorrenze. I risultati aggiuntivi riguardano pratiche e viste diverse. Per isolare l'effetto della finestra usare la tabella comune sopra.

### Esempi da aprire

- Confrontare [ATT nella tabella inferiore](val/pef-1031-ATT-p1-1912x1012-100.png) e [LAV nella tabella superiore](val/pef-1031-LAV-p1-1912x1012-100.png). La pratica C20 conserva la fase IST.
- Nelle [due linee della proposta SAL](val/pef-1026-ATT-p5-1912x1012-100.png) controllare il numero della prima riga, il rapporto e l'importo. La linea F2 rimane visibile come confronto.
- Nel [dettaglio CONSAP a 2560 pixel](val/pef-1025-LAV-p6-2560x1440-100.png) la data finiva nella descrizione ricostruita. In P1 rimane nella colonna Scadenza. La [scheda EA-19](../../../docs/problemi-edge-agent.md#ea-19) distingue questo controllo dalla verifica della garanzia in Excel.

## Come orientarsi

La [matrice di copertura](copertura.csv) collega ciascuna pratica sintetica al contesto e all'istante di riferimento nell'Elenco. Il video documenta il tipo, l'evidenza, lo stato e la fase. Le altre pagine e i loro dati sono ricostruzioni del simulatore. La colonna sulla terna precedente confronta tipo, stato e fase con il solo [gruppo dell'ultimo adattamento](../lilt/train/manifest.jsonl). Una terna presente può corrispondere a prodotti diversi.

Ogni riga dei manifest descrive un'apertura di pagina. Il campo `file` indica il PNG nella stessa cartella. Due passi possono puntare alla stessa immagine. Nelle finestre larghe, per esempio, la data è già visibile prima dello scorrimento. `duplicate_of` rinvia all'osservazione da contare. `pair` identifica la stessa pratica, lo stesso stato e la stessa vista nelle diverse configurazioni.

| Gruppo | Pratiche | PNG distinti | Uso |
|---|---:|---:|---|
| [train](train/manifest.jsonl) | 24 | 1.607 | P2 usa i 1.211 PNG con `fit=true`. |
| [val](val/manifest.jsonl) | 8 | 635 | Confronto a parità di pratica e verifica delle cause di errore. |
| [test](test/manifest.jsonl) | 8 | 561 | Pratiche riservate al candidato congelato. Solo controlli della qualità del corpus. |

Le immagini sono PNG nativi di Chromium sul sito PEF del ramo, con testi sintetici, senza fotogrammi né pratiche del catalogo didattico. Il generatore riusa la struttura dei 24 casi noti, assegna nuovi identificativi e sostituisce le identità personali. Il soggetto istituzionale Fondo Prima Casa può ricorrere. La variante SAL a due fidi in C03 è simulata. Per C20 le due osservazioni di V08, ATT e LAV, conservano numero pratica e NDG. In APP la fase vuota non genera una parola da apprendere.

## Geometria e qualità

Il [riepilogo](summary.json) registra i conteggi e le impronte delle sorgenti. Per ciascuna vista raggiungibile si ripete la pratica a 1912 × 1012, 2560 × 1440 e 2880 × 1620 al 100%. A 1912 × 1012 si ripete anche al 90% e al 110%. Lo zoom varia l'impaginazione CSS della replica. Una sesta dimensione ruota fra le altre cinque del corpus precedente. Una settima è estratta in modo riproducibile dalla chiave pratica. Alcune pratiche sono ripetute con viewport 1536 × 864 e fattore di scala del dispositivo 1,25, quindi PNG 1920 × 1080. Il fattore di Chromium è una simulazione della densità di pixel.

La priorità operativa resta sulle finestre massimizzate e grandi. Qui si misura la pagina già inquadrata. Dalla larghezza in pixel della pagina non si ricava la quota di monitor occupata. Queste prove lasciano aperti il desktop remoto reale, il posizionamento delle finestre, il riconoscimento DINOv3 e la verifica dell'esportazione della pratica.

- `values` contiene i valori visibili, verificati sul registro sintetico. `fields` riporta i segmenti DOM e le coordinate nei pixel del PNG. In Gestione Fidi fa fede la prima linea proposta. Le righe successive conservano il numero di riga.
- `eligible` richiede i campi minimi della vista. Note compresse, testi di nota incompleti, Home, Ricerca e Note a Istruttoria restano fuori dall'addestramento. Il tooltip generico del fido non diventa un tooltip CONSAP. Il badge BM non vale come B.
- Il campione di validazione comprende anche viste con campi minimi incompleti. Si valutano soltanto i valori visibili. Le parole OCR incerte o in conflitto ricevono `IGNORE` per l'assegnazione dei ruoli. I valori attesi restano nel denominatore.
- Le pagine sono correlate. I risultati contano valori di singole pagine e non stimano quante pratiche siano complete. Il test indipendente rimane separato anche quando due pratiche usano lo stesso modello di mutuo.

## Riproduzione

Usare una cartella di lavoro vuota, Python con Playwright e Pillow per il rendering e gli ambienti OCR e LiLT del progetto per i rispettivi passaggi. I percorsi di esempio partono dalla radice del repository. L'esecuzione richiede le autorizzazioni previste dal progetto.

La prova usa il sito della revisione `546da0e`, Chromium 156.0.8078.79, lingua it-IT, il rilevatore locale `PP-OCRv6_det_small.onnx` con SHA-256 `090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f` e OCRia-nano. Le impronte del lettore, di LiLT, del decoder e delle parole della prova sono in `val/probe-results.json`.

```bash
scripts=bper-emulator/desktop
base=work/layout-v2
for split in train val test
do
  python "$scripts/render_pef_layout.py" "$base/raw" --split "$split" --chromium /usr/bin/chromium
  python "$scripts/render_pef_layout.py" "$base/raw" --split "$split" --chromium /usr/bin/chromium --extra
done
python "$scripts/layout_manifest.py" "$base/raw" "$base/corpus"
python "$scripts/layout_fields.py" "$base/corpus" "$base/ocr" --detector "$EDGE_AGENT_DET_MODEL"
python "$scripts/layout_fields.py" "$base/corpus" "$base/ocr"
```

Per preparare le parole e le etichette dell'intero gruppo di addestramento, aggiungere `--train` alle ultime due chiamate. Il secondo passaggio scrive `train/samples.jsonl.gz`. Il comando non avvia l'addestramento. Usare una nuova cartella OCR se si cambia lettore o rilevatore.

Per ripetere il confronto sui PNG già disponibili, copiare il solo gruppo `val` in una cartella di lavoro e usare una cache OCR vuota. Eseguire i due passaggi rispettivamente negli ambienti OCR e LiLT.

```bash
scripts=bper-emulator/desktop
base=work/confronto-pef
mkdir -p "$base"
cp -R data/pef-beta/lilt-layout-v2/val "$base/val"
python "$scripts/layout_fields.py" "$base" "$base/ocr" --detector "$EDGE_AGENT_DET_MODEL"
python "$scripts/layout_fields.py" "$base" "$base/ocr" --baseline "$base/val/baseline"
```

Il controllo confronta le impronte delle immagini e le risposte attese. In `comparison.by_shape` separa le letture mantenute, recuperate, perse e ancora errate o mancanti. Il comando salva il riscontro e segnala un errore se si perde un valore prima corretto o compare una nuova fase su una riga APP vuota. Per valutare il prossimo candidato rispetto a P1 usare `--baseline data/pef-beta/lilt-layout-v2/val` nell'ultimo comando, conservando la copia di lavoro separata.
