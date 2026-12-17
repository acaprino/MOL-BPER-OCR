# Desktop multiapplicativi

[Atlante offline](indice.html) · [Rapporto](rapporto.md) · [Piano e risultati](matrice.csv) · [Copertura](copertura.csv) · [Contratto di utilizzo](../../docs/adr/0077-desktop-multiapp.md)

Aprire `indice.html` in Chromium o Firefox aggiornato mantenendo la struttura del repository. La galleria funziona da file locale. Il pannello iniziale contiene il confronto prima e dopo. Si può cercare per ID, selezionare un preset e combinare i filtri. Frecce destra e sinistra per sfogliare, Esc per chiudere. Il comando dei riquadri alterna geometrie, campi e immagine libera. La vista 1:1 usa i pixel del PNG. I dettagli compressi sono incorporati nell’HTML, la decodifica richiede DecompressionStream. Le miniature sono solo anteprime del browser.

## Perimetro e split

Il [manifest](manifest.jsonl) è l’inventario unico di **3.949 schermate**, tutte in `immagini/`. Per aprire una schermata usare `file`, relativo a questa cartella. Per unire audit, esempi e riferimenti usare `id`. Il [navigatore del processo](../processo-mutui/indice.html) legge gli stessi record e gli stessi PNG. L’atlante si apre su **Tutte**. Il filtro **Utilizzo** distingue gli esempi d’addestramento dai casi riservati, anche quando lo split di origine coincide.

| Utilizzo | PNG | In `examples.jsonl` | Impiego consentito |
|---|---:|:---:|---|
| `addestramento` | 1.405 | Sì | Fit |
| `validazione` | 772 | Sì | Scelta di candidato e soglie |
| `test` | 772 | Sì | Controllo interno sigillato |
| `consultazione` | 600 | No | Ispezione e confronto |
| `controllo_congelato` | 200 | No | Controllo precedente immutabile |
| `test_robustezza` | 200 | No | Verifica di robustezza a candidato fissato |

Il solo ingresso DINOv3 è [examples.jsonl](examples.jsonl), derivato dalle 2.949 righe con `ammesso_trainer=true`. Il fit usa solo `split=addestramento` di questo ingresso. La selezione sul solo split del manifest includerebbe 399 immagini destinate alla consultazione. Le immagini con misure mancanti conservano valori nulli e il motivo in `limiti`. Gli identificativi di provenienza, gli usi dichiarati alla fonte e le decisioni pregresse disponibili sono in `origine`. I relativi nomi di file sono riferimenti d’archivio. I collegamenti attivi puntano tutti a `immagini/desktop-NNNNNN.png`.

I 190 fascicoli in [pratiche.jsonl](pratiche.jsonl) comprendono i 96 del piano, i 48 della guida del processo e i 46 profili già noti presenti nei test di robustezza. Per i negativi senza pratica il riferimento può essere nullo. Il trainer verifica le impronte del manifest e degli esempi e legge l’intero monitor. Gli ID, i riquadri, la pratica e il testo DOM servono alla supervisione e restano fuori dall’input visivo.

Le 96 pratiche del piano appartengono a 12 famiglie, ciascuna con quattro casi di addestramento, due di validazione e due di controllo. Le due famiglie prima casa CONSAP hanno canali distinti. Si generano le viste consentite dalla pratica, ad esempio le righe con garanzia pubblica richiedono il Fondo. Per ciascuna vista e split sono previste una finestra massimizzata, una libera, una con applicativo retrostante e una coperta, tranne il desktop vuoto. Nel training si aggiungono affiancamento, uscita dal monitor e una seconda finestra libera. La matrice aumenta la quota delle nove viste, ripete i contesti più rari e completa ogni coppia pratica-vista ammissibile con almeno una scena pulita. Le note compatte e quelle espanse hanno obiettivi distinti di copertura.

- `addestramento` alimenta il fit. Per le patch, dopo l’estrazione per schermata, si campionano al massimo due volte i campioni della classe più rara senza ripetere indici. Il classificatore usa i pesi di frequenza già previsti. I conteggi grezzi restano disponibili.
- `validazione` serve alla scelta del modello e delle soglie.
- `controllo` è il test interno. `embed` lo salta salvo scelta esplicita di `--include-test`. Fissati candidato e soglie si usa `check` con lo split di controllo. I tre split condividono l’emulatore, quindi serve anche una verifica indipendente sul dominio finale.

I dati sono candidati per la testa di classificazione dello schermo. L’idoneità OCR, LiLT e le prestazioni DINOv3 richiedono misure distinte. Nessun addestramento è parte della generazione.

### Catalogo operativo

Le 96 chiavi `schermo-*` identificano le pratiche del trainer. Il catalogo operativo di 366 esercizi usa chiavi `mutui-*` e rimane esterno al trainer. Alcuni numeri di pratica e NDG sintetici sono stati assegnati indipendentemente in entrambi i contesti. Per i collegamenti usare le chiavi complete. Escludere gli esercizi con numeri sovrapposti da eventuali importazioni future. Le 48 chiavi `mutui-*` presenti nell’inventario servono esclusivamente per consultazione e controllo congelato.

## Come leggere una riga

| Gruppo | Significato |
|---|---|
| `id`, `file`, `sha256`, `origine`, `provenienza`, `strumento`, `seed` | Identità dell’immagine, generatore e impronta del PNG. `qualita.pixel_sha256` riguarda i byte RGB decodificati. |
| `caso_generatore`, `tipologia_gruppo`, `pratica_emulatore`, `tipologia`, `tipo`, `pratiche_visibili` | Gruppo sempre assegnato nel piano del trainer. La pratica attiva e la tipologia operativa sono nulle per il fuori processo. L’insieme delle pratiche rappresentate include in modo conservativo tutti i record della tabella, anche quelli oltre lo scroll. |
| `applicativo_esatto`, `piattaforma`, `formato`, `pagina`, `vista`, `step`, `step_grafo` | Il catalogo lega le varianti al nodo del [grafo](../processo-mutui/grafo.json). I nodi locali `esterno.*` e `estensione.word_case` sono definiti nel [catalogo](catalogo.json). Step nullo fuori dalle nove viste di acquisizione. |
| `stato`, `fase`, `stato_qtask`, `nel_processo`, `ruolo` | Stato della pratica e dell’incarico, anche quando il testo non è esposto. `successivo` identifica il segmento successivo della lavorazione. La presenza nel processo non implica lo scatto. |
| `scatto_atteso`, `classe_head`, `motivo_no`, `campi_richiesti`, `campi_assenti` | Esito per la finestra obiettivo. Un impedimento geometrico ha priorità sul motivo funzionale. Istruzioni, menu, Home, Ricerca e altri stati PEF fuori catalogo restano `pef_altra`. Le altre applicazioni, comprese quelle di supporto, sono `estraneo` per la testa PEF. |
| `dimensione`, `window_box`, `viewport_box`, `foreground_box`, `window_original`, `viewport_original` | Monitor in pixel e rettangoli [sinistra, alto, destra esclusa, basso escluso]. Le coordinate originali possono superare il monitor. Le altre sono ritagliate al monitor. Nessuna finestra sul desktop vuoto. L’adattatore usa solo in quel caso il monitor come segnaposto senza bersaglio. |
| `visibilita`, `occlusioni`, `dialoghi`, `altre_finestre` | Frazione geometrica del viewport originale visibile dopo il taglio e le coperture esterne. I dialoghi interni sono elencati a parte. La finestra obiettivo può essere in parte dietro un’altra. Le finestre secondarie hanno annotazioni proprie. |
| `zoom`, `ui_scale`, `variante`, `container`, `sfondo`, `tema`, `barra`, `difficolta`, `scroll` | Zoom di layout in percentuale, fattore dispositivo, configurazione della scena, difficoltà e spostamenti DOM in pixel CSS. Lo zoom è richiesto al layout. Alcune superfici hanno contenitori a dimensione fissa. |
| `campi_leggibili` | Nome, valore e rettangolo del frammento visibile, eventualmente riga ed etichetta. `testo` indica testo privo di identificatore di dominio. I frammenti multilinea portano `parziale`. Una lista vuota è prevista in assenza di testo certificabile. |
| `fonte_forma`, `riferimenti`, `video_scenario`, `riscontro`, `estensione` | Riferimenti a tempi del [grafo](../processo-mutui/grafo.json), delle viste dell’emulatore o della [specifica](../../docs/processo-mutui.md). `pagina_video` indica una pagina documentata, `contesto` una ricostruzione e `documentazione` una fonte non video. `simulazione` identifica scenari aggiunti. Il video di scenario riguarda la famiglia di pratica. |
| `split`, `uso` | Unica assegnazione del fascicolo. `ammesso_trainer` decide l’inclusione negli esempi. `uso` distingue i controlli congelati dal test interno. |

Per lo step 6 il tooltip di un fido ordinario usa `tooltip_descrizione_fido`. Il valore CONSAP è riservato alla relativa linea. Per lo step 9 la politica della testa ammette l’anteprima riconoscibile. Per l’estrazione completa usare `nota_integrale` e la regola del [lettore](../../docs/adr/0063-visibilita-nota-della-richiesta.md). Il campo è vero solo se la concatenazione dei frammenti leggibili coincide con il testo sintetico, trascurando gli spazi.

Il generatore misura le righe DOM con Range, verifica il clipping, controlla il primo elemento in sei punti della regione e scarta intersezioni con finestre coprenti. I tooltip hanno gestione distinta per i livelli trasparenti agli eventi del mouse. I campi form sono conservativi. Clipping subpixel, font, testo coperto all’interno di singoli glifi e parti prive di identificatore rendono possibile qualche omissione. Non sono trascrizioni manuali del monitor.

## Riproduzione

La riproduzione richiede Git con la storia del simulatore disponibile fino al commit `872da74`. L’acquisitore carica da quel commit le risorse dell’interfaccia e applica `bper-emulator/desktop/capture.patch` in una directory temporanea. In questo modo le correzioni di cattura restano isolate dagli esercizi del simulatore interattivo.

Dalla radice del repository, con Python, Pillow con supporto X11, NumPy, Playwright e Chromium installati. La versione di Chromium è nel manifest. Il generatore espone su loopback solo le risorse del simulatore e i fascicoli sintetici. Per la parte con browser reale usare un server X11 dedicato e isolato, 1364 × 1024, senza altri programmi, notifiche o dati personali. Impostare DISPLAY e XAUTHORITY per quel display, con CHROME_PATH se necessario. Il processo con `--headed` legge l’intero monitor. Gli altri processi usano viewport nativi senza acquisire il desktop della macchina.

```bash
python bper-emulator/desktop/capture.py work/desktop
python bper-emulator/desktop/capture.py work/desktop --headed
python -m tools.desktop_multiapp work/desktop
```

Il generatore scrive in un’area temporanea. `--shard 0/4` fino a `--shard 3/4` divide il lavoro headless. `--keys` e `--ids` limitano la riproduzione a singole viste o immagini. Il comando con cartella di lavoro richiede il piano completo e accetta solo una riproduzione identica, per evitare sovrascritture. Font, porta di loopback, browser e ambiente grafico possono cambiare i pixel.

Per ricalcolare l’audit e tutti gli indici a partire dai PNG esistenti basta `python -m tools.desktop_multiapp`. Il comando rilegge ogni PNG, verifica le impronte degli insiemi riservati, i gruppi, le etichette, la geometria e il piano. I [risultati per file](audit.jsonl) comprendono anche quattro riferimenti esterni di regressione in `tests/fixtures/desktop`. La [tracciabilità](tracciabilita.csv) associa ciascun ID alla sua origine e, per i 1.000 monitor già disponibili, a un analogo funzionale del piano. Le frecce dell’atlante rispettano i filtri. Il pulsante **Vedi analogo** apre la schermata corrispondente.
