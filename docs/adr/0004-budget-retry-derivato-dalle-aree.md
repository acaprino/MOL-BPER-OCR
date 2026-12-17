# 0004 — Estrazione da file, ritagli e tentativi mirati

**Stato** · Accettata  
**Origine** · 17/08/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0010, 0018, 0019

## Motivazione e scelta

Identità, contenuto e recupero delle aree deboli hanno requisiti distinti. Un modulo senza tabella è legittimo. Il ritaglio è consentito solo con profilo e geometria compatibili. Il nuovo tentativo integra campi con provenienza verificabile.

## Conseguenze e limiti

Un tentativo aggiuntivo ha un costo e può introdurre soggetti estranei. Conservare i filtri di ammissione anche quando la tabella di partenza è vuota.

<a id="adr-0004"></a>

## Leggere prima l’identità, poi il contenuto e infine le aree deboli

CLI e Tkinter condividono la stessa pipeline VLM per screenshot. Una pagina può contenere una sola nota e nessuna tabella: l’assenza di molti campi è quindi normale. Il motore conserva le letture affidabili e concentra i passaggi successivi sulle aree deboli.

### Ordine delle decisioni

1. **Anchor.** Leggere NDG e denominazione. Un valore sotto `ANCHOR_CONF_MIN` (default 0,95) viene annullato prima di costruire il suggerimento per il main. Un anchor accettato prevale sulla lettura main dello stesso identificatore. Con `STOP_ON_ANCHOR_UNCERTAIN` attivo e entrambi gli anchor nulli, il motore termina dopo questa passata.
2. **Main e retry.** Leggere campi e tabelle, applicare gli anchor e normalizzare `tipo`. Rileggere HEADER, BODY e FOOTER nell’ordine dichiarato quando esistono campi assenti o sotto `RETRY_CONF_MIN`. I cinque tooltip transitori sono letti nel main. [Geometria dei ritagli](0004-budget-retry-derivato-dalle-aree.md#adr-0010) · [Ammissione delle righe](0004-budget-retry-derivato-dalle-aree.md#adr-0019)
3. **Coerenza e pubblicazione.** Applicare le regole sui tooltip dopo i retry. Se un retry ha recuperato `tipo`, quel valore sopravvive anche in presenza del tooltip BMB. Appiattire i primi quattro soggetti, produrre le voci canoniche e calcolare lo stato sull’identità finale. [Merge e provenienza dei soggetti](0004-budget-retry-derivato-dalle-aree.md#adr-0018)

### Perché il budget dipende dalle aree

Il default è `2 + len(AREA_TO_FIELDS)`, oggi cinque passate logiche. Con quattro, su «Note da Richiesta» header e corpo possono consumare entrambi i retry perché hanno campi assenti. Proprio la nota in fondo resta senza rilettura. Un override più basso sacrifica le ultime aree deboli.

Ogni risposta alimenta il riepilogo di token, costo stimato e latenza. Gli errori transitori del provider possono provocare tentativi di rete all’interno di una passata. Il budget limita le aree rilette e non determina una spesa massima. [Sequenza nel motore](../../src/extraction/pipeline.py) · [Test del budget](../../tests/test_pipeline_retry.py) · [Test di precedenza e coerenza](../../tests/test_pipeline_postprocessing.py)

<a id="adr-0010"></a>

## Applicare il ritaglio VLM solo ai file con inquadratura calibrata

Il ritaglio principale elimina il navigatore per dare più spazio ai campi. Il navigatore è dimensionato in pixel CSS. Su una cattura di 1536 × 1032 la frazione sinistra 0,18 cadeva a x=276 e tagliava l’NDG `32084406` fino a lasciare `06`. Anche il solo rapporto d’aspetto inganna: un’immagine 1280 × 1024 differisce di appena lo 0,09% dal riferimento 848 × 679.

| Ingresso della pipeline VLM | Immagine inviata al main | Immagine inviata all’anchor |
|---|---|---|
| File, aspetto entro il 5% da 848/679 e lato lungo tra 800 e 900 px | Ritaglio `CONTENT_CROP` | Fascia superiore del ritaglio |
| File fuori famiglia o immagine in memoria con impostazioni predefinite | Frame intero dopo il limite dimensionale | Stesso frame intero |

Solo l’ingresso da file abilita normalmente il controllo di taratura. L’immagine in memoria richiede un consenso esplicito del chiamante tramite `allow_content_crop`. La pipeline registra `_content_crop` e distingue i due percorsi nei ritagli di debug.

Fuori taratura, anche le bande di retry possono includere navigatore o menu. Un retry può riempire una tabella vuota con le regole di ammissione previste. Una tabella già popolata sopravvive anche se il retry propone più righe. Rimangono due limiti: un file estraneo con geometria compatibile può superare il controllo e le bande dei retry scalari possono cadere su contenuto diverso dal previsto. [Test di taratura e sostituzione delle tabelle](../../tests/test_content_crop.py) · [Ammissione dei soggetti](0004-budget-retry-derivato-dalle-aree.md#adr-0019)

<a id="adr-0018"></a>

## Appiattire i soggetti con merge e provenienza del vincitore

- **Interessa:** `extraction/pipeline.py`
- **Test:** `tests/test_pipeline_postprocessing.py`, `tests/test_content_crop.py`

L'ordine del post-processing resta invariato. Per ciascuno dei primi quattro
soggetti, ogni valore `ndg`, `denominazione` e `ruolo` diventa un candidato
per il campo numerato corrispondente. Il candidato conserva la confidenza
della riga e la sezione `soggetti_table` e compete con lo scalare corrente
tramite `merge_field_sources()`, che usa `pick_best()`:

- un valore non nullo prevale su uno nullo;
- a parità di nullità prevale la confidenza maggiore;
- a parità di confidenza resta lo scalare corrente.

Se vince il candidato tabellare, `_field_sources` riceve l'origine della
tabella accettata: `CONTENT_MAIN` oppure `RETRY_BODY`. Se vince lo scalare,
la sua sorgente resta invariata. Una lista vuota non propone candidati.

Un dizionario `table_sources`, locale a `extract_from_image()`, parte da
`CONTENT_MAIN` e viene passato come argomento keyword facoltativo a
`_retry_areas()` e `_merge_tables()`. Solo un retry BODY la cui tabella viene
accettata aggiorna la relativa origine. Il risultato pubblico non aggiunge
metadati di provenienza delle tabelle.

I criteri di accettazione delle tabelle restano quelli esistenti: sulla
famiglia calibrata prevalgono più righe, poi la confidenza media maggiore a
parità di righe; fuori calibrazione BODY può soltanto riempire una tabella
vuota, come stabilito dall'ADR 0010. Un retry rifiutato conserva sia la
tabella corrente sia la sua origine.

### Alternative valutate

- **Lasciare la tabella sempre prioritaria.** Continua a perdere scalari
  migliori e tratta un valore nullo come una correzione affidabile.
- **Usare le righe solo per gli scalari mancanti.** Evita di cancellare valori,
  ma impedisce a una lettura tabellare con confidenza maggiore di migliorarli.
- **Memorizzare l'origine sull'istanza della pipeline.** Espone estrazioni
  concorrenti a uno stato condiviso che appartiene al singolo risultato.
- **Aggiungere un nuovo campo diagnostico all'output.** Allarga il contratto
  pubblico senza necessità per attribuire i dodici scalari finali.

### Conseguenze e verifica

Appiattimento, retry e consolidamento usano la stessa preferenza fra valori.
La provenienza degli scalari provenienti dai soggetti segue il vincitore
senza modificare selezione delle tabelle, budget o campi canonici.

Restano limiti espliciti: i candidati tabellari del flatten non aggiungono
`evidence_text`, il main assegna `CONTENT_MAIN` anche ai campi assenti e le
regole di coerenza non registrano una nuova origine. `_field_sources` non è
quindi una cronologia completa delle trasformazioni.

`test_flatten_preserves_the_better_scalar_value` protegge valori nulli,
confidenze inferiori e parità sulle tre colonne dei soggetti.
`test_flatten_adopts_a_better_main_table_value` e
`test_flatten_reports_the_retry_source_for_an_adopted_table` verificano le
origini dei candidati vincenti. Gli altri casi di
`test_pipeline_postprocessing.py` coprono riempimento fuori calibrazione,
rifiuto e sostituzione calibrata delle tabelle, con la rispettiva provenienza.
`test_content_crop.py` mantiene il vincolo geometrico sulle tabelle dei retry.

<a id="adr-0019"></a>

## Filtrare i soggetti del retry che riempie una tabella vuota

- **Interessa:** `extraction/pipeline.py`
- **Test:** `tests/test_pipeline_retry_subjects.py`, `tests/test_content_crop.py`

Quando la tabella `soggetti` corrente è vuota, `_merge_tables()` filtra le righe
proposte da RETRY_BODY prima della selezione della tabella. Ogni riga accettata
deve avere `confidence >= RETRY_CONF_MIN` e almeno uno fra `ndg` e `denominazione`
non nullo secondo `is_nullish()`. La soglia include il valore esatto e riusa la
configurazione esistente, senza aggiungere una nuova variabile d'ambiente.

Il filtro opera per riga: una riga affidabile sopravvive anche accanto a righe
anonime o deboli. Solo le righe filtrate possono raggiungere il flatten. La
regola si applica sia alle immagini calibrate sia ai frame fuori calibrazione;
la fonte RETRY_BODY viene attribuita soltanto se una tabella viene accettata.

Non cambiano la selezione delle tabelle `soggetti` già popolate, i criteri per
`fidi`/`garanzie`, le passate richieste né il budget di chiamate. Non viene
introdotto un gate basato sulla pagina riconosciuta.

### Alternative valutate

- **Usare la sola confidenza media della tabella.** Righe molto sicure possono
  nascondere altre righe deboli o anonime; il controllo per riga evita che queste
  ultime vengano accettate insieme alle prime.
- **Rifiutare l'intera tabella mista.** Perderebbe le righe che soddisfano entrambi
  i requisiti e che possono recuperare dati mancanti.
- **Disabilitare BODY sulle pagine senza soggetti.** Richiede una classificazione
  di pagina disponibile e affidabile in tutti gli ingressi, non presente nel
  contratto attuale della pipeline.

### Conseguenze e verifica

Una riga priva di identificativi non può più inizializzare la tabella soltanto
perché è più lunga di una lista vuota. Confidenza e presenza di un identificativo
non provano però che la riga esista nell'immagine: una riga allucinata con entrambi
i requisiti può ancora passare. Non si dichiara un miglioramento misurato di
accuratezza o una riduzione delle chiamate al provider.

I test coprono soglia, nullish, identificativo singolo e tabelle miste su entrambi
i percorsi geometrici. Il fixture dei test di crop ora contiene un NDG leggibile:
quelle asserzioni mantengono il vincolo di inquadratura, mentre i casi anonimi
vengono verificati dalla nuova suite dedicata senza allentare le asserzioni.
