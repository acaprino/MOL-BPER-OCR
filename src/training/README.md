# Dataset e modelli su screenshot HD dell'emulatore

I dataset nativi nascono dal browser che esegue l'emulatore BPER a scala nativa.
Il corpus `emulator-hd-v1` contiene PNG da **1912 × 1012** per il PEF e da
**1920 × 945** per la Scheda Privati, con etichette derivate dallo stato e dal DOM
dell'emulatore. Ogni pratica sintetica appartiene a un solo gruppo. Le registrazioni
sono fonti per lo sviluppo e la verifica di fedeltà dell'emulatore.

## Testa dello schermo su mutui-desktop-v1

[Contratto dei dati](../../data/mutui-desktop-v1/README.md) · [Grafo e indici](../../data/processo-mutui-v1/README.md) · [ADR 0073](../../docs/adr/0073-grafo-mutui-e-desktop.md)

Gli 800 desktop nativi hanno 48 chiavi sintetiche. Le 399 immagini di addestramento, 201 di validazione e 200 di controllo coprono tutte le classi della testa. Il trainer legge `examples.jsonl` nella radice di `mutui-desktop-v1`. Non passargli il manifest aggregato da 1.000 schermate. Il modulo `tools.screen_head_corpus` verifica le impronte e apre l’intero monitor. `--extraneous` rimane obbligatorio per l’interfaccia comune, ma gli esempi `native_desktop` contengono già i negativi.

Nell’ambiente di training con il backbone disponibile, dalla radice del progetto si possono usare i comandi seguenti.

```bash
python -m tools.train_screen_head embed --corpus data/mutui-desktop-v1 --extraneous data/mutui-desktop-v1 --out outputs/mutui-token-v1 --workers 3
python -m tools.train_screen_head fit --corpus data/mutui-desktop-v1 --embeddings outputs/mutui-token-v1 --out outputs/mutui-head-v1
```

Il primo comando estrae i token dei tre gruppi. Il secondo esegue il fit sul gruppo di addestramento e misura la validazione. Usare `--control` solo una volta fissati i candidati e le soglie. Consultare prima la colonna di riferimento 1912 × 1012 e poi forma e larghezza. Questo lotto è tutto a scala 100%. Per la verifica a scale diverse conservare i corpus dedicati.

La definizione di positivo dipende dall’obiettivo. Per la testa attuale usare `classe_head` e `scatto_atteso`. Per un esperimento di riconoscimento del processo esteso usare `nel_processo`, `ruolo`, `applicativo_esatto` e `step_grafo` del manifest nativo. Una schermata di Q-Task può essere un passo del processo e restare fuori dal catalogo PEF. Per un modello di stato usare solo stati verificabili a schermo. L’incarico corrente può essere noto al simulatore e assente dai pixel.

## Test DINOv3 su desktop sintetici

Dopo aver fissato il candidato sul controllo nativo, usa il [lotto 01 (serie v1)](../../data/desktop-multiapp/README.md)
da `/recvol/genai-desktop-v1/` sul volume `ocria-nano-train`. Misura separatamente
le 46 pagine PEF in cornici diverse e i 54 esempi esterni al processo. Le pratiche
PEF sono note al training. Questo test di robustezza rimane separato dal test cieco
e non alimenta il fit, la calibrazione o gli esempi di riferimento.
[Indice dei dati](../../data/README.md) · [Procedura DINOv3](../../docs/avvio-dinov3-desktop.md) · [ADR 0069](../../docs/adr/0069-test-robustezza-desktop.md)

### Testa dello schermo intero

`tools/train_screen_head.py` addestra, su DINOv3 congelato, teste che dicono che cosa mostra il monitor
intero: una schermata del PEF (e quale pagina) oppure un programma estraneo al processo. Usano lo stesso
passaggio del modello con cui il desktop già confronta lo schermo con gli esempi
([ADR 0067](../../docs/adr/0067-schermo-intero-riconosciuto-per-esempi.md)), quindi una sola lettura a 512 px.
La tecnica, passo per passo, è nella [guida tecnica](../../docs/riconoscimento-schermo-intero.md).
La testa `patch` scelta dal proprietario è nel pacchetto ([ADR 0070](../../docs/adr/0070-schermo-intero-letto-per-patch.md))
e decide lo scatto automatico ([ADR 0071](../../docs/adr/0071-la-testa-decide-lo-scatto.md)): una testa nuova
cambia quello che il desktop acquisisce, quindi si sostituisce solo dopo una nuova misura.

- **Esempi.** `tools/screen_head_corpus.py` campiona finestre (massimizzate, libere, a metà schermo) su monitor
  di forme diverse e chiede al simulatore ogni pagina alla dimensione esatta della sua finestra; la pagina è
  incollata senza ridimensionarla in un desktop disegnato (`tools/desktop_scenes.py`). I programmi estranei sono
  screenshot qualsiasi in `<cartella>/<gruppo>/*.png`, mostrati interi oppure dentro le stesse cornici disegnate.
  Una pratica e un gruppo stanno in un solo insieme: addestramento, validazione, controllo.
- **Candidati.** `esempi` (i vicini più simili, la regola distribuita con esempi nuovi), `lineare` (testa lineare
  sul token di classe), `patch` (testa a due strati su ogni patch: conta le patch che mostrano il PEF, la pagina
  è quella che ne nomina di più, e le patch dicono anche dove sta la pagina).
- **Regola.** Le soglie vengono dalla validazione. Il controllo si legge una volta con `--control` e `choose`
  tiene il candidato con meno schermi estranei accettati, poi con più schermate PEF giuste. Il
  [lotto 01 (serie v1)](../../data/desktop-multiapp/README.md) si misura solo dopo, con `measure`, che non riceve etichette
  né riquadri.

```bash
python -m tools.screen_head_corpus --url http://127.0.0.1:8765 --practices <chiavi.txt> \
    --extraneous <cartella> --content-only <prefisso> --out <corpus>
node bper-emulator/capture_scene_pages.cjs --url http://127.0.0.1:8765 --plan <corpus>/captures.json --out <corpus>/captures
python -m tools.train_screen_head embed --corpus <corpus> --extraneous <cartella> --out <token>
python -m tools.train_screen_head fit --corpus <corpus> --embeddings <token> --out <esito>            # validazione
python -m tools.train_screen_head fit --corpus <corpus> --embeddings <token> --out <esito> --control  # una volta
python -m tools.train_screen_head measure --head <esito>/screen-head-patch.json --lot data/desktop-multiapp --lotto v1 --out <file>
```

Prima misura (16 dicembre 2026, 46 pratiche sintetiche di ruolo `addestramento`, 4.269 schermi estranei da
raccolte pubbliche): sul controllo, 992 estranei e 572 schermate PEF.

| Lettura | Estranei accettati | PEF con applicativo e pagina giusti |
|---|---|---|
| Esempi distribuiti | 3 | 425 |
| `esempi` | 27 | 510 |
| `lineare` | 0 | 539 |
| `patch` | 1 | 561 |

La regola tiene `lineare` per un solo esempio. Il 16 dicembre 2026 il proprietario ha scelto `patch` come
candidata: la testa è stata congelata (SHA-256 `29420be6…` nel formato dello strumento; gli stessi pesi sono
ora `src/edge-agent/assets/templates/bper/screen-head.json`, SHA-256 `7f0730d5…`) e misurata una volta sul **lotto 02 nativo**, mai
letto prima: le 15 pratiche sintetiche di ruolo `controllo` (`VAL_SYNTH_PRACTICES`), che la testa non ha mai
visto, a scala dello schermo 100%, 125% e 150%, e 1.594 schermi estranei da fonti non usate prima (OmniACT e
altre pagine WebSight).

```bash
python -m tools.screen_head_corpus --url <simulatore con --profiles> --practices <controllo.txt> \
    --extraneous <cartella nuova> --content-only <prefisso> --per-page 6 \
    --scale 1 --scale 1.25 --scale 1.5 --lot lotto-02 --seed 2 --out <lotto>
python -m tools.train_screen_head check --head <esito>/screen-head-patch.json --corpus <lotto> \
    --embeddings <token del lotto> --split lotto-02 --out <file>
```

| Lettura sul lotto 02 | Estranei accettati (su 1.594) | PEF giuste (su 1.440) | Scala 100% | Scala 125% | Scala 150% |
|---|---|---|---|---|---|
| Esempi distribuiti | 4 | 1.111 | 367/480 | 373/480 | 371/480 |
| `lineare` | 1 | 1.367 | 450/480 | 460/480 | 457/480 |
| `patch` (congelata) | 0 | 1.410 | 475/480 | 468/480 | 467/480 |

`patch` riconosce come PEF tutte le 1.440 schermate; le 30 pagine sbagliate sono scambi tra le tre pagine di
dettaglio, 22 su 30 dove la pagina ha meno di 500 px di altezza e mostra solo la parte comune. La conferma della
pagina dal testo (ADR 0066) resta necessaria.

Nel pacchetto la testa nomina le famiglie con le chiavi del catalogo (`screen 1`, `screen 4`, `screen 5`,
`screen 9`), come gli esempi della 0067: `fit --control` la scrive nel formato del desktop (`screen_head.py`),
con pesi identici a quelli misurati, e `check` sul lotto 02 ridà gli stessi numeri. Per sostituirla si copia
`<esito>/screen-head-patch.json` in `src/edge-agent/assets/templates/bper/screen-head.json` dopo una nuova
scelta. Il proprietario ha accettato le fonti degli schermi estranei (ADR 0071); restano da misurare cornici di programmi non disegnate da
`tools/desktop_scenes.py`: il lotto 01 è l'unica misura di quel tipo, ed era già stato letto.

## Qualsiasi risoluzione e dimensione di finestra

L'edge-agent deve funzionare a qualsiasi risoluzione del monitor e con qualsiasi
dimensione della finestra del browser, massimizzata o no
([ADR 0049](../../docs/adr/0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)).
`emulator-hd-v1` ha una sola dimensione PEF: nessun modello addestrato su questo corpus
è verificato per il requisito, e il router non lo soddisfa. Il 4 dicembre 2026 ha rifiutato
Gestione Fidi e scambiato la variante dell'Elenco in Chrome massimizzato su un
monitor 1920 × 1200.

Un nuovo dataset contiene ogni vista e ogni negativo a più dimensioni, impaginate dal
browser e mai ridimensionate. Le misure si leggono per forma e per fascia di larghezza
e di proporzione, partendo dalla colonna di controllo 1912 × 1012.

### Etichette 7 e 8 dei corpus catturati prima del 4 dicembre 2026

Fino al 4 dicembre 2026 l'emulatore dava le viste 7 e 8 alle prime due righe delle
Garanzie. La [guida](../../docs/guida-pef.md#27-fidi-e-garanzie) le definisce dal testo:
7 è il tooltip di CONSAP DR BIS, 8 quello di IPOTECA, in qualunque riga. `emulator-hd-v1`,
`emulator-shapes-v1`, `emulator-shapes-v2` ed `emulator-shapes-train-v1` sono stati catturati
con la regola vecchia. I valori dei campi sono giusti, ma i nomi delle viste 7 e 8 sono
sbagliati quando la prima garanzia non è CONSAP DR BIS. Nel catalogo predefinito
dell'emulatore succede in 69 pratiche inventate su 78. Lo stesso vale per la testa del
router distribuita e per ogni misura per vista fatta su questi corpus. Una nuova cattura va
in una nuova radice versionata, mai in una di queste.

Fotogrammi con etichetta 7 o 8, per corpus. Nessun fotogramma passa da 8 a 7. Le
etichette corrette sono nella radice `labels-7-8-v1` del volume: un manifest per corpus,
ricavato dai valori del DOM di quel corpus. I lettori le applicano solo se le ricevono
(`read_shape_corpus(root, labels=...)`, `routing_examples(screens, labels=...)`). Senza
manifest leggono le etichette per riga.

| Corpus | Gruppo | Da 7 a 8 | Tooltip senza campo | Etichetta giusta |
|---|---|---:|---:|---:|
| `emulator-hd-v1` | addestramento | 83 | 33 | 55 |
| `emulator-hd-v1` | controllo | 8 | 1 | 13 |
| `emulator-hd-v1` | test | 10 | 3 | 7 |
| `emulator-shapes-v1` | controllo | 88 | 11 | 143 |
| `emulator-shapes-v1` | test | 110 | 33 | 77 |
| `emulator-shapes-v2` | controllo | 128 | 16 | 208 |
| `emulator-shapes-v2` | test | 160 | 48 | 112 |
| `emulator-shapes-train-v1` | addestramento | 1.586 | 655 | 1.029 |

Il desktop chiede al router solo la pagina Gestione Fidi e legge le viste da 5 a 8 dal
testo del tooltip ([ADR 0050](../../docs/adr/0050-vista-gestione-fidi-letta-dal-testo.md),
proposto). Il riconoscimento della pagina non dipende dalle etichette 7 e 8.

### Set per forma di finestra

Due radici del volume `ocria-nano-train` contengono le pratiche di `emulator-hd-v1`
catturate a più dimensioni, con i valori attesi dei campi. Ogni radice ha il suo marcatore
e la cattura rifiuta di sovrascriverla.

| Radice | Pratiche | Contenuto |
|---|---|---|
| `emulator-shapes-v2` | controllo e test | 13 forme nominate, 3 dimensioni casuali per pratica (90), la Home in ogni dimensione |
| `emulator-shapes-train-v1` | addestramento | le stesse forme, 3 dimensioni casuali per pratica (360), anche scorse fino in fondo, 377 Home |
| `emulator-shapes-control-random-v1` | controllo | 6 dimensioni casuali per pratica (90, 18 per fascia di larghezza e 30 per fascia di proporzione), la colonna 1912 × 1012, la Home in ogni forma, viste 7 e 8 dal testo |
| `emulator-shapes-control-small-v1` | controllo | 3 dimensioni casuali per pratica sotto i 1400 px di larghezza (45, da 1029 a 1397 px), la colonna 1912 × 1012, la Home in ogni forma, viste 7 e 8 dal testo. Serve alla fascia sotto i 1400 px, che nel gruppo di test di `emulator-shapes-v2` ha solo 17 viste |
| `emulator-shapes-test-random-v1` | test, letto una volta | come il controllo, con altre 90 dimensioni; il lettore lo apre solo con `unseal=True`. Misura unica del candidato congelato il 5 dicembre 2026 (ADR 0050): 724 viste su 733, la cella più bassa al 98,34 %. Non va più usato per scegliere o tarare |

Le dimensioni casuali vanno da 1024 a 3840 px di larghezza e da 600 a 2100 di altezza,
con proporzioni tra 1,2 e 2,6. Le estrae un seme ricavato dalla pratica. Il lettore
`tools/window_shape_corpus.py` conta come vista 1 l'Elenco che entra intero, uguale
alle colonne estese, e scarta i tooltip identici alla pagina sotto, elencandoli.

Ogni comando parte con `.\.venv\Scripts\python.exe -m modal run` dalla radice del progetto.
Ogni cattura ha una prova breve (`shapes-smoke`, `shapes-train-smoke`) da lanciare prima.

| Passo | Comando |
|---|---|
| Cattura controllo e test | `tools/modal_synth_retrain.py --stage shapes-capture` |
| Cattura addestramento | `tools/modal_synth_retrain.py --stage shapes-train-capture` |
| Router distribuito, per forma | `tools/modal_shape_routing.py` |
| Lettura dei campi distribuita, per forma | `tools/modal_shape_extraction.py` |
| Testa del router: scelta sul controllo | `tools/modal_train_shape_router.py::main` |
| Curva per numero di dimensioni casuali | `tools/modal_train_shape_router.py::curve` |
| Candidato nel router del desktop, sul controllo | `tools/modal_train_shape_router.py::check --candidate <nome> --rule split` |
| Tempo per fotogramma | `tools/modal_train_shape_router.py::timing` |
| Misura unica sul test del candidato congelato | `tools/modal_train_shape_router.py::freeze --candidate <nome> --rule split` |
| Cattura del lotto di controllo sotto i 1400 px | `tools/modal_synth_retrain.py --stage lot-control-small-capture` (prova: `lot-control-small-smoke`) |
| Testa misurata nell'artefatto del desktop | `tools/modal_train_shape_router.py::promote` |
| Localizzatore della finestra, sul controllo | `tools/modal_train_shape_router.py::locate_rerun` e `::desktop_shipped` |
| Guardia delle schermate vuote, sul controllo | `tools/modal_train_shape_router.py::blank_guard_run` |
| Esempi di schermi interi per il riconoscimento ([ADR 0067](../../docs/adr/0067-schermo-intero-riconosciuto-per-esempi.md)) | `python tools/build_screen_references.py <cartella> --out <file>` |

`freeze` scrive in `shape-router-v1/frozen/` e rifiuta ogni altra misura sul test finché
quella cartella contiene un candidato.
`promote` scrive in `src/edge-agent/assets/templates/bper/dinov3-router.json` la testa misurata sul
lotto di test. Rifiuta una testa con un hash diverso da quello registrato prima della misura, o che il
desktop non sa eseguire, e lascia invariati backbone, riferimenti spaziali e rilevatore.
I test per forma girano con `tools/modal_tests.py --args "tests/test_window_shape_corpus.py tests/test_dinov3_router.py"`.

## Preparare i dataset

Esegui i comandi dalla radice del progetto. Ogni elaborazione gira su Modal.

1. Acquisisci gli screenshot quando pubblichi una nuova versione del corpus.

   ```powershell
   .\.venv\Scripts\python.exe -m modal run --detach tools/modal_synth_retrain.py --stage capture
   ```

2. Genera i set di righe OCRia-nano e i bundle LiLT. LiLT usa la versione del lettore
   scelta con `--rec-run`. Il suo bundle di test contiene solo le pratiche di test.

   ```powershell
   .\.venv\Scripts\python.exe -m modal run --detach tools/modal_synth_retrain.py --stage ocr-lines
   .\.venv\Scripts\python.exe -m modal run --detach tools/modal_synth_retrain.py --stage ocr-dataset
   ```

Gli screenshot e i dataset stanno nel volume Modal `ocria-nano-train`, sotto
`emulator-hd-v1/`. I riepiloghi e i manifest sono in `outputs/emulator-hd-v1/`.
Il corpus pubblicato contiene 2.050 screenshot e 143.962 ritagli di righe OCR.

| Split | Pratiche | Screenshot | Ritagli di righe |
|---|---:|---:|---:|
| Addestramento | 120 | 1.633 | 114.866 |
| Controllo | 15 | 212 | 14.870 |
| Test | 15 | 205 | 14.226 |

Il riepilogo della cattura si trova in `archive-meta/capture_summary.json`, quello
dei ritagli in `ocr-lines.json` e quello dei bundle LiLT in `ocr-datasets-<rec-run>.json`.
Il bundle di test LiLT contiene le sole 205 schermate riservate. Il benchmark DINO
usa le viste PEF etichettate per il router. [Risultati e criteri](../../docs/adr/0044-corpus-emulatore-hd.md)

## Addestrare e misurare

- **Router.** Il runner DINOv3 usa il gruppo di controllo per le soglie. Il confronto
  con DINOv2 usa il gruppo di test. `--sides` indica la dimensione dell'ingresso
  del modello, applicata dopo la lettura del PNG nativo.

  ```powershell
  .\.venv\Scripts\python.exe -m modal run --detach tools/modal_train_dino_router.py --sides 224,448
  ```

- **OCRia-nano.** Avvia `--stage train-rec --rec-run emulator-hd-rec-v1` dopo la
  generazione dei set di righe. Le epoche sono valutate sul gruppo di controllo.
- **LiLT.** Avvia `--stage train-lilt` dopo la preparazione dei bundle. Usa
  `--stage eval-test --lilt-dir <checkpoint>` per misurare il candidato congelato.

Per riprodurre le metriche e la provenienza delle versioni già distribuite,
consulta [la cronologia dei modelli](../../docs/ocr-lilt.md) e
[l'inventario dei pesi](../../models/README.md).

## Aggiungere una vista, uno step o un applicativo

Questi passi evitano gli errori che hanno lasciato il router valido a una sola
dimensione di finestra.

1. **Emulatore.** Riproduci la vista e i suoi stati (tooltip, schede interne,
   scorrimenti) con un URL o un gesto ripetibile. Le etichette vengono dal DOM.
   Una vista si identifica dal suo contenuto, come la definisce la
   [guida](../../docs/guida-pef.md), mai dalla posizione: riga, ordine o indice. Aggiungi
   un test che sposta il contenuto in un'altra riga e controlla che l'etichetta resti la
   stessa. L'emulatore ha numerato i tooltip delle garanzie per riga fino al 4 dicembre
   2026, e la vista 7 mostrava l'ipoteca in 57 pratiche inventate su 78.
2. **Negativi.** Cattura anche le pagine dell'applicativo raggiungibili ma fuori
   catalogo: home, ricerca, schede vicine. La Home PEF mancava, e nessuna misura
   diceva come la trattava il router.
3. **Dimensioni.** Cattura ogni stato con le forme nominate e con le dimensioni
   casuali, nelle pratiche di addestramento, controllo e test. Lascia impaginare la
   pagina al browser: uno screenshot ridimensionato o ritagliato non equivale a
   un'altra finestra. Tre forme con PNG da 1920 × 945 (finestra massimizzata, zoom
   90 % e 110 %) hanno dato errori diversi. Quando una finestra bassa fa scorrere la
   pagina, cattura anche le posizioni scorse.
4. **Stato della pagina.** Usa la procedura di cattura del corpus: caricamento
   concluso, clic che aprono il contenuto, mouse lontano dai tooltip. Una prova a mano
   senza questi passi dà numeri diversi.
5. **Catalogo ed etichette.** Aggiorna il [catalogo dei processi](../../processes/README.md),
   il catalogo delle viste `src/edge-agent/assets/templates/bper/prompts.json` e le
   etichette del router in `tools/dino_router_benchmark.py`.
6. **Addestramento e soglie.** Addestra con tutte le dimensioni. Scegli soglie e
   checkpoint sul gruppo di controllo e misura il test una volta sul candidato congelato.
7. **Misura.** Leggi prima la colonna di controllo: deve riprodurre il risultato
   pubblicato. Poi controlla ogni forma e ogni fascia con la soglia dell'ADR 0049. Un
   totale alto non basta.
8. **Percorso reale.** Prova anche la finestra con schede e barra degli indirizzi,
   inquadrata da `normalize_frame()`, massimizzata e ridotta. Il riconoscimento non deve
   dipendere dal programma che ospita la pagina: ripeti la prova con cornici diverse
   dalla barra in alto (pannello laterale, barra di stato, cornice di un applicativo
   desktop), chiare e scure. Le misure del 15 dicembre 2026 e ciò che lasciano aperto
   sono nell'[ADR 0065](../../docs/adr/0065-vista-elenco-letta-dal-testo.md#indipendenza-dal-contenitore).
   Dichiara nel catalogo (`src/edge-agent/assets/workflow.json`, chiave `recognition`) le scritte
   che dicono l'applicativo, le sue pagine e le sue fasi, e misurale su pagine nude, dentro
   altre finestre e su schermate reali ([ADR 0066](../../docs/adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md)).
   Per il riconoscimento a immagini aggiungi schermate intere dell'applicativo alla cartella degli
   esempi, almeno 3 per pagina, e ricostruisci il file con `tools/build_screen_references.py`
   ([ADR 0067](../../docs/adr/0067-schermo-intero-riconosciuto-per-esempi.md)). La testa per patch
   (`screen-head.json`) conosce solo le pagine con cui è stata addestrata: aggiungi la pagina a `PAGES` e
   `PAGE_KEY` in `tools/screen_head_corpus.py`, ricostruisci gli esempi, riaddestra e rimisura la testa
   ([ADR 0070](../../docs/adr/0070-schermo-intero-letto-per-patch.md)); fino ad allora la chiama estranea o
   «PEF senza pagina» e, poiché la testa decide lo scatto ([ADR 0071](../../docs/adr/0071-la-testa-decide-lo-scatto.md)),
   il desktop non la acquisisce in automatico.
9. **Test e documenti.** Aggiungi i casi ai test per forma e aggiorna questa pagina e
   [l'inventario dei modelli](../../models/README.md). Se cambia una regola, scrivi un
   nuovo ADR.
