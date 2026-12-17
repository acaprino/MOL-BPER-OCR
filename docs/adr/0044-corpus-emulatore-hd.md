# 0044 — Corpus nativo, ruoli e separazione per pratica

**Stato** · Accettata. La misura unica è solo una colonna di controllo  
**Origine** · 03/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0027, 0032, 0049

## Motivazione e scelta

Il simulatore genera immagini native a dimensioni diverse. Una pratica appartiene a un solo split. Archivio CLI, registrazioni e dati consultabili restano separati dagli ingressi ammessi ai modelli. Il formato 1912 × 1012 rimane il riferimento per confrontare le misure.

## Conseguenze e limiti

Misurare per forma e fascia dimensionale, includendo Home e viste fuori catalogo. Il requisito di qualsiasi risoluzione resta aperto per l’estrazione oltre circa 2800 pixel di larghezza.

<a id="adr-0044"></a>

## Screenshot HD nativi dell'emulatore per i dataset dei modelli

Le dimensioni fisse identificano il lotto storico. La verifica corrente include dimensioni variabili.

Addestramento, calibrazione, validazione e test di DINO, OCRia-nano e LiLT usano solo PNG nativi generati dall'emulatore. Il corpus versionato usa **1912 × 1012** per PEF e **1920 × 945** per Scheda Privati. Il manifest dichiara la provenienza e la geometria. Le catture vengono assegnate per pratica e verificate per evitare che un'immagine identica attraversi gli split.

Le soglie DINO vengono scelte sul gruppo di controllo. LiLT usa un bundle separato per il test del candidato congelato. I ritagli per OCRia-nano derivano dalle stesse catture e ne ereditano il ruolo. La risoluzione 224 o 448 px si applica al tensore di ingresso DINO dopo aver letto il PNG nativo. [Comandi e manifest](../../src/training/README.md)

### Verifica

La prima versione, `emulator-hd-v1`, contiene 2.050 screenshot di 150 pratiche sintetiche. Il router è stato misurato su 134 viste del processo, incluse 44 con tooltip, e 15 schermate **Note a Istruttoria** fuori processo.

| Router | Viste corrette | Tooltip corretti | Fuori processo accettate |
|---|---:|---:|---:|
| DINOv2 distribuito | 41/134 | 0/44 | 7/15 |
| DINOv3 prototipi, 224 px | 114/134 | 37/44 | 0/15 |
| DINOv3 testa lineare, 224 px | 131/134 | 43/44 | 0/15 |
| DINOv3 prototipi, 448 px | 121/134 | 35/44 | 0/15 |
| DINOv3 testa lineare, 448 px | 131/134 | 41/44 | 0/15 |

Il confronto misura il routing a partire dal viewport dell'emulatore. La misura del rifiuto copre il distrattore Note a Istruttoria. [Esecuzione Modal](https://modal.com/apps/alfio-caprino/main/ap-8nhArdqRycnoaRJ6A401MZ)

I test verificano il rifiuto di geometrie e provenienze estranee al corpus, lo split per pratica e il conteggio degli errori. [Test del corpus](../../tests/test_emulator_hd_corpus.py) · [Test del benchmark](../../tests/test_dino_router_benchmark.py)

<a id="adr-0027"></a>

## Conservare il ruolo e la tracciabilità delle pratiche storiche

### Decisione

In `data/dataset/pratiche.csv` le 33 pratiche revisionate conservano il ruolo assegnato nelle misure storiche: 18 addestramento, 2 controllo e 13 test. La pratica di riferimento 51350695 era già stata usata per sviluppare il motore. `read_archive()` rifiuta ruoli sconosciuti o mancanti. `include_test` rende esplicita la lettura delle pratiche riservate.

Il 24 novembre 2026 è stata ammessa la lettura OCR delle schermate di test, anche su Modal, prima del congelamento. Se una lettura ha guidato una scelta, il registro dell'archivio ne conserva traccia perché influisce sull'indipendenza della misura. I valori riservati restano esclusi dalla scelta dei parametri. [Registro dell'archivio](../../data/README.md)

### Ambito

Questi ruoli permettono di interpretare i checkpoint e le valutazioni esistenti. Dal 3 dicembre ogni nuovo dataset per addestramento, calibrazione, validazione o test dei modelli proviene dal corpus HD sintetico, con split per pratica ([0044](0044-corpus-emulatore-hd.md)). [Test del lettore dell'archivio](../../tests/test_training_dataset.py)

<a id="adr-0032"></a>

## Conservare schermate e verità della CLI in `data/dataset`

- L'archivio strutturato risiede in `data/dataset/`. Le fonti documentali ricevute sono conservate a parte in `data/fonti/`. L'archivio comprende
  - `pratiche/<id>/<pagina>-<NN>.png`: le 240 schermate in perimetro delle 33 pratiche, con nomi uniformi
    (`elenco`, `soggetti`, `gestione-fidi`, `note`, `scheda-privati`; base per prima, due cifre).
    Le 22 schermate off-topic non entrano.
  - `schermate.csv`, `valori.csv`, `pratiche.csv`: schermata (pagina, numero, variante, impronta,
    dimensioni), verità (2.051 valori con campo, chiave canonica ed esito) e ruolo di ogni pratica.
- I risultati CLI e i ritagli di debug vanno in `OUTPUT_DIR`, per default `outputs/<nome cartella input>`. Il corpus dedicato ai modelli segue l'ADR 0044.
- Il ruolo di ogni pratica (addestramento 18, controllo 2, test 13, ADR 0027) è conservato; lotto e
  gruppo no.
- `tools/build_dataset_archive.py` ha prodotto l'archivio dalla v3.5 e dal vecchio archivio delle
  pratiche, verificando l'impronta di ogni immagine prima di scrivere. Rifiuta una destinazione
  non vuota.
- `resolve_ground_truth()` legge i valori di una cartella da `dati.csv` se c'è, altrimenti da
  `valori.csv` due livelli sopra (`load_dataset_truth()`, chiavi come `elenco-01`); resta, per ultimo,
  il `pratiche.xlsx` accanto alla cartella. L'input predefinito della CLI è
  `data/dataset/pratiche/51350695`.
- `dati.csv` e `fotogrammi.json` della pratica di riferimento (`screen 1..9`), che il simulatore e i
  test del catalogo di pagine leggono, stanno in `tools/reference/`.

### Provenienza dei bundle storici

Le tre tabelle collegano ogni schermata alla pratica e ai valori revisionati. Consentono di ricostruire la provenienza delle misure archiviate. Per i dataset dei nuovi modelli vale l’ADR 0044.

### Conseguenze e verifica

- Il vecchio albero resta nella storia git: `git checkout b2d4b80 -- data` lo ripristina. I due
  `model.safetensors` (1,1 GB ciascuno), che git non ha mai avuto, sono stati spostati in
  una cartella fuori dal repository.
- L'archivio ha le stesse 33 pratiche, 240 schermate e 2.051 valori della v3.5, ogni immagine con la
  stessa impronta e ogni valore su una schermata esistente.
- Per `51350695` la CLI carica dalle nuove tabelle le stesse 77 terne (schermata, campo, valore) del
  vecchio foglio, a parte la chiave della schermata (`Elenco_dx` diventa `elenco-02`); le nove
  schermate di riferimento hanno gli stessi byte.
- Suite completa (compresi i 18 test del classificatore DINOv2 che leggono le schermate di
  `51350695`) verde; test nuovi in `tests/test_dataset_archive.py`, `tests/test_practice_truth.py` e
  `tests/test_training_dataset.py`.
- Il dataset ricostruito dall'archivio con le vecchie letture OCR di 149 schermate di addestramento e
  controllo (rinominate) dà 147 esempi identici a quelli della v3.5 per valori, etichette, esito degli
  allineamenti e impronte; negli altri 2 una parola è spostata fino a 3 px. L'audit degli split passa.
- Non verificato in locale: i test di browser del simulatore (`tests/browser`); i loro percorsi sono
  stati aggiornati ma non eseguiti.

<a id="adr-0049"></a>

## Riconoscere ed estrarre a qualsiasi risoluzione e dimensione di finestra

### Contesto

Il 4 dicembre 2026 la dist `EdgeAgent_2026-12-04_OFFLINE` non ha riconosciuto le viste PEF dell'emulatore aperto in Chrome massimizzato su un monitor 1920 × 1200. Il router DINOv3 era stato addestrato, calibrato e misurato solo su screenshot di 1912 × 1012 (ADR 0044). Il risultato di 131 viste corrette su 134 valeva solo a quella dimensione, e nessuna misura lo mostrava.

Prove a mano con gli stessi pesi della dist, su pagine dell'emulatore:

| Vista | Finestra 1912 × 1012 | Finestra 1920 × 1065 (Chrome massimizzato su 1920 × 1200) |
|---|---|---|
| Elenco Pratiche, risultato della ricerca | Risultato ricerca, corretta | Colonne estese, variante sbagliata |
| Elenco Soggetti | Riconosciuta | Riconosciuta, punteggio più basso |
| Gestione Fidi e Garanzie | Riconosciuta | Rifiutata |

Una finestra Chrome reale di 1700 × 1050 su Elenco Soggetti è stata rifiutata. La Home PEF non faceva parte né del catalogo né dei negativi del corpus. Nelle prove il router l'ha rifiutata, ma nessun test lo garantiva.

### Decisione

L'edge-agent riconosce le viste ed estrae i campi a qualsiasi risoluzione del monitor e con qualsiasi dimensione della finestra del browser, massimizzata o no. Il requisito vale per ogni modello del percorso offline (router DINOv3, rilevatore e lettore OCR, LiLT) e per ogni vista, step o applicativo che verrà aggiunto al flusso.

Ogni dataset dei modelli segue queste regole. Provenienza dall'emulatore e split per pratica restano quelli dell'ADR 0044.

1. Addestramento, controllo e test contengono ogni vista a più dimensioni di finestra. Il browser impagina ogni dimensione: niente screenshot ridimensionati, ritagliati o incollati. Quando una finestra bassa fa scorrere la pagina, entrano anche le posizioni scorse.
2. Le dimensioni sono di due tipi: forme nominate e dimensioni casuali con seme fisso per pratica. Le forme nominate coprono i monitor comuni con Chrome massimizzato, finestre ridotte, lo zoom del browser, la scala di Windows e la dimensione di controllo 1912 × 1012.
3. Le pagine raggiungibili dall'operatore ma fuori catalogo entrano come negativi a ogni dimensione. Oggi sono la Home PEF e Note a Istruttoria.
4. Le metriche si riportano per forma e per fascia di larghezza e di proporzione. Un totale non dimostra il requisito.
5. La colonna di controllo 1912 × 1012, catturata con la stessa procedura, deve riprodurre il risultato pubblicato. Solo dopo si leggono le altre colonne.
6. Soglie e checkpoint si scelgono sul gruppo di controllo, con tutte le dimensioni. Il test misura una volta il candidato congelato (ADR 0027).
7. La verifica include il percorso reale di cattura: finestra con schede e barra degli indirizzi, inquadrata da `normalize_frame()`.
8. Quando a una dimensione la pagina non mostra un campo, l'esito viene dal DOM e il campo non conta come errore del modello.

**Accettazione del router.** In ogni fascia almeno il 97 % delle viste è corretto, il livello di 131 su 134, e nessuna vista fuori catalogo è accettata. La soglia dell'estrazione si fissa con la prima misura di OCR e LiLT per fascia.

**Intervallo verificato.** Le dimensioni casuali coprono larghezze da 1024 a 3840 px e altezze da 600 a 2100 px. Una dimensione usata dagli operatori fuori da questo intervallo lo allarga e richiede una nuova misura.

La procedura per una nuova vista, un nuovo step o un nuovo applicativo è nella [guida all'addestramento](../../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo).

### Alternative scartate

- **Ridimensionare o ritagliare il fotogramma verso 1912 × 1012.** Il browser cambia colonne, a capo e barre di scorrimento insieme alla finestra. Nelle prove il ritaglio alle proporzioni dell'addestramento ha recuperato Elenco e Soggetti, ma Gestione Fidi su una sola delle due pratiche provate.
- **Chiedere all'operatore una finestra di dimensione fissa.** Escluso dal requisito.

### Verifica

Il set `emulator-shapes-v1` del 4 dicembre 2026 contiene 3.740 screenshot delle 30 pratiche di controllo e di test in 11 forme, con la Home in ogni forma. La colonna di controllo riproduce il risultato pubblicato: 131 viste corrette su 134 nel test, con la stessa matrice di confusione. Sul gruppo di controllo la stessa colonna dà 130 su 137, il 94,9 %: anche alla sua dimensione di addestramento la testa distribuita resta sotto il 97 %. Il router distribuito, sul gruppo di test:

| Forma | PNG | Viste corrette | Viste rifiutate | Pagine esterne accettate |
|---|---|---:|---:|---:|
| Controllo | 1912 × 1012 | 131/134 | 1 | 0 |
| Massimizzata su 1366 × 768 | 1366 × 633 | 40/134 | 15 | 0 |
| Massimizzata su 1600 × 900 | 1600 × 765 | 57/134 | 16 | 0 |
| Massimizzata su 1920 × 1080 | 1920 × 945 | 81/134 | 17 | 0 |
| Massimizzata su 1920 × 1200 | 1920 × 1065 | 59/134 | 54 | 0 |
| Massimizzata su 2560 × 1440 | 2560 × 1305 | 44/104 | 42 | 0 |
| Finestra 1700 × 1050 | 1684 × 955 | 56/134 | 15 | 0 |
| Finestra 1280 × 720 | 1280 × 720 | 35/134 | 30 | 0 |
| Zoom 90 % su 1920 × 1080 | 1920 × 945 | 65/124 | 47 | 0 |
| Zoom 110 % su 1920 × 1080 | 1920 × 945 | 61/134 | 30 | 0 |
| Scala di Windows 125 % su 1920 × 1080 | 1920 × 911 | 38/134 | 18 | 0 |

Le viste né corrette né rifiutate hanno ricevuto il nome di un'altra vista. Le pagine esterne sono le 15 Note a Istruttoria di ogni forma e la Home, rifiutata in tutte le 11 forme.

Tre forme producono PNG da 1920 × 945 e danno 81, 65 e 61 viste corrette: l'errore dipende dall'impaginazione del browser, non dalla dimensione in pixel. A 2560 × 1440 la tabella dell'Elenco entra intera, quindi Risultato ricerca e Colonne estese sono la stessa immagine in 30 pratiche su 30. Lo stesso accade con lo zoom al 90 % in 10 pratiche. Il conteggio esclude queste immagini doppie.

Il set `emulator-shapes-v2` aggiunge 90 dimensioni casuali, 3 per pratica, e Chrome massimizzato su 3840 × 2160 (PNG 3840 × 2025) e su 1280 × 1024 (PNG 1280 × 889). Contiene 5.527 screenshot con i valori attesi dei campi. Le forme della v1 danno gli stessi risultati. Sul gruppo di test il router distribuito riconosce 30 viste su 119 a 3840 × 2160 e 35 su 134 a 1280 × 1024. Sulle dimensioni casuali riconosce il 34 % delle viste: il 62 % tra 1400 e 1999 px di larghezza, il 25 % oltre i 2800 px.

Nelle finestre più larghe il router accetta la Home come vista del flusso: a 3840 × 2160 e in 10 delle 90 dimensioni casuali, larghe da 2766 a 3619 px. È l'unica pagina esterna accettata.

La lettura dei campi distribuita (PP-OCRv6, OCRia-nano e LiLT), misurata sugli stessi screenshot del gruppo di test, regge meglio del router. A 1912 × 1012 sono corretti il 94,5 % dei campi interi. Nelle forme larghe fino a 1920 px la quota va dal 92 % al 95 %, a 2560 × 1440 è del 90,4 % e a 3840 × 2160 scende al 63,7 %, con 9 valori inventati. Sulle dimensioni casuali è intorno al 93 % fino a 2800 px di larghezza e dell'82,5 % oltre.

La Scheda Privati ha ancora una sola dimensione, 1920 × 945.

I test per forma sono in `tests/test_dinov3_router.py`. `test_router_recognizes_the_held_out_pages_at_each_named_window_shape` verifica ogni forma nominata, `test_router_recognizes_the_held_out_pages_in_each_random_window_size_bucket` ogni fascia di larghezza e di proporzioni delle dimensioni casuali, entrambi con il criterio del router sul gruppo di test di `emulator-shapes-v2`. Con la testa distribuita passa solo la colonna di controllo. Le altre 12 forme e le 7 fasce sono segnate `xfail(strict=True)`: quando una testa nuova le supera diventano errori, e il segno va tolto. Il lettore del set è verificato in `tests/test_window_shape_corpus.py`. I comandi sono nella [guida all'addestramento](../../src/training/README.md#set-per-forma-di-finestra).

Il primo riaddestramento della testa del router, il 4 dicembre 2026, usa `emulator-shapes-train-v1`: 26.232 schermate delle pratiche di addestramento in tutte le forme nominate e in 3 dimensioni casuali per pratica, anche scorse fino in fondo, più 377 Home. Con il backbone fermo sono stati confrontati sul gruppo di controllo tre ingressi: il fotogramma schiacciato a 224 px, lo stesso con bande che conservano le proporzioni, e il fotogramma schiacciato a 448 px. Il migliore, a 448 px, riconosce ogni forma nominata tra il 97,7 % e il 100 %, non accetta pagine esterne e rifiuta sempre la Home. Nelle fasce casuali si ferma tra l'84 % e l'88 % e scambia soprattutto le quattro viste di Gestione Fidi. Sulle sue schermate di addestramento le stesse fasce vanno dal 96,8 % al 99,7 %. Sul controllo la fascia peggiore sale con le dimensioni casuali per pratica, 76,5 %, 80,7 % e 84,0 % con 1, 2 e 3, ma con guadagni che calano; la fascia tra 1400 e 1999 px resta all'87 % e quella sotto i 1400 px scende con la terza dimensione. Non supera il criterio, quindi la testa distribuita resta quella addestrata a 1912 × 1012. Il candidato è stato misurato una volta sul gruppo di test.

Il set è disegnato da Chrome su Linux nei container Modal. Misura l'effetto della forma della finestra, non la resa dei caratteri di Windows.
