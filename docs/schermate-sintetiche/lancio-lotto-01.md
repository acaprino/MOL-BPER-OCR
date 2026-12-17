Esegui questo compito nel repository `D:\Projects\MOL-BPER-OCR`. Ispeziona le evidenze, genera il lotto, verifica ogni immagine e crea tutti gli artefatti richiesti. Non fermarti a un piano.

> **Uso storico del lotto 01.** Il percorso `data/genai-desktop-v1` è stato assorbito in [desktop-multiapp](../../data/desktop-multiapp/README.md). Cercare il lotto nelle informazioni di origine dei record `test_robustezza`. Queste immagini restano escluse dal fit e dalla scelta delle soglie. Conservare il lotto originale senza rigenerarlo.

# Lotto 01: 100 schermate sintetiche di desktop con Nano Banana

## Risultato

Il [lotto 01 pubblicato](../../data/desktop-multiapp/README.md) comprende 100 PNG ora censiti nel manifest unificato. Se è già presente, verifica le posizioni accettate nel suo manifest e termina senza nuove generazioni. Non sovrascrivere una versione pubblicata. Per un nuovo lancio usa una cartella di lavoro distinta sotto `outputs\`.

Il lotto 01 serve al test di robustezza di DINOv3 dopo la selezione del candidato ([ADR 0069](../adr/0069-test-robustezza-desktop.md)). Sono esclusi addestramento dei pesi, taratura, banca dei riferimenti, OCR e LiLT. La tolleranza ±10 è specifica di questa versione. Per un nuovo corpus applica i requisiti dell'[ADR 0068](../adr/0068-corpus-genai-multi-applicativo.md) prima di pubblicarlo.

Composizione delle 100 accettate:

| Modalità | Quante | Contenuto |
|---|---:|---|
| B | 40 | cornice disegnata dal modello, pagina PEF incollata dall'emulatore |
| A | 6 | pagina PEF ridisegnata dal modello a partire da uno screenshot dell'emulatore |
| C | 24 | terminale AS/400 5250 |
| D | 30 | altri programmi e desktop vuoto |

## Evidenze da leggere prima

- `outputs\nano-banana-pilot\`: immagini, `manifest.jsonl`, `pilot_v11_metrics.json` del secondo giro del 15/12/2026 e gli eventuali script del pilota. Usa lo stesso OCR (rilevatore `PP-OCRv6_det_small.onnx` e lettore `models\ocria-nano-rec\rec_latin.onnx` in `.venv-ocr`).
- `bper-emulator\capture_window_sizes.cjs` e `capture_training_archive.cjs` (`waitStep`): come si apre una pratica su una vista (`?practice=<chiave>&loading=off#<step>`) e quando la pagina è pronta. Gli step sono 1 Elenco, 4 Soggetti, 5–8 Gestione Fidi nei suoi quattro stati, 9 Note.
- `docs\adr\0044-corpus-emulatore-hd.md` e `0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md`.

## Lavoro richiesto

### Chi genera le immagini

Ogni immagine è generata dalla generazione d'immagini nativa dell'ambiente in cui stai girando: Gemini (Nano Banana), oppure lo strumento di image generation già incluso nel tuo harness, per esempio quello di Codex. Non usare altri servizi, altre API, modelli locali (Llama, Stable Diffusion e simili) o altri modelli d'immagine, e non disegnare cornici, desktop o terminali con codice (Pillow, HTML reso in un browser, SVG) al posto della generazione. Il codice locale serve solo a tre cose: catturare la pagina dall'emulatore, incollarla nel riquadro magenta della modalità B e controllare le immagini. Se il tuo ambiente non ha una generazione d'immagini nativa, lo stato è `bloccato`.

### Per tutte le immagini

1. Chiedi il taglio **2K** con l’opzione dello strumento, se disponibile. Indica sempre il rapporto e la misura nel prompt. Leggi `dimensione` dal file originale. Registra lo strumento e l’ID che restituisce per il modello. Se l’ID manca, indica il limite nel rapporto e usa `null` per il modello, senza dedurlo dal nome dello strumento. Per la prova sotto i 2000 px valgono le regole di arresto.
2. Ogni immagine ha un seme e un insieme di parametri estratti dalla tabella più sotto. Con lo stesso seme si ricostruisce lo stesso prompt. Estrai combinazioni compatibili. Una seconda finestra visibile dietro richiede una finestra libera o affiancata in primo piano. In B tieni notifiche e altre finestre fuori dal riquadro magenta. Per una finestra massimizzata richiedi che copra l’intera area di lavoro disponibile.
3. In A e B usa solo pratiche di ruolo `sintetica` da `/api/practices.json`. Escludi sempre il ruolo `test` (ADR 0027). Ricava le etichette dai parametri del prompt e, per la fase in modalità B, dal navigatore dell’emulatore. Scarta una scena che contraddice le etichette, senza rietichettarla.
4. Per `massimizzata` ometti `wallpaper {wallpaper}` dalla scena e aggiungi al blocco comune la frase seguente, adattando il lato alla posizione della barra delle applicazioni. Se la barra è nascosta la finestra tocca tutti e quattro i lati. Per il desktop vuoto ometti ogni istruzione di finestra.

   `The foreground window is maximized. Its outer frame touches the top, left and right edges of the screen and ends exactly at the top of the bottom taskbar. No desktop strip, wallpaper, other window or gap is visible around it.`

5. Anteponi a ogni prompt questo blocco:

```text
### ROLE
You produce a realistic Windows desktop screenshot of a fictional Italian bank employee's workstation.

### GLOBAL RULES
- Output one full-screen screenshot, as captured by the operating system: no photo of a monitor,
  no device mockup, no perspective, no reflections, no hands, no watermark, no caption.
- Render all UI text crisp and legible, in the fonts the named program really uses.
- The display runs at {ui_scale}% Windows scaling: size title bars, toolbars, tabs and the taskbar as a
  real {ui_scale}% display shows them. Program toolbars together take at most 15% of the screen height.
- Operating system and every program are in Italian: menus, toolbars, notification bars, tooltips.
- Every person name, tax code, account number and amount on screen is fictional; use plausible
  Italian names and numbers.
- Keep the exact on-screen strings given in quotes, spelled exactly as written.
- Aspect ratio: {aspect_ratio}. Render at 2K with at least 2000 pixels on the long edge.
```

### Contenitore per A e B

Compila `{window_controls}` con una sola variante. Inserisci `{browser_extras}` soltanto dove è visibile un browser.

- **Browser** — `Show {browser_extras}. The active tab reads "{tab_title}". The address bar shows "pef.intranet.local/nuovapef/pratica".` Specifica il menu richiesto nella barra del browser (tre punti verticali per Chrome, orizzontali per Edge, tre linee per Firefox). Per Edge in modalità IE chiedi anche l’avviso italiano della modalità.
- **Sessione remota** — usa la variante browser dentro la sessione e richiedi in più la barra di connessione RDP o la cornice di Citrix Workspace, secondo il parametro.
- **App web installata** — `Show a standalone installed Windows app. Only one compact title bar reading "{tab_title}" with window controls sits above the content. The content starts directly below it. No tabs, address bar, URL, bookmarks or browser toolbar.` Ometti dal prompt il dominio, il percorso della pagina e tutti gli extra del browser.

### Modalità B (40)

Prompt:

```text
### TASK
Generate a Windows desktop screenshot in which the web page area of one program window is a single
flat rectangle filled with pure magenta #FF00FF, with sharp edges and no text, shadow or gradient inside it.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program in the foreground: {container}, window state {window_state}. {window_controls}
- Other visible elements: {occlusion}.

### MAGENTA AREA
- Fill the viewport up to its inside edges, below all title bars and toolbars, above the status bar
  if present and between any side panels. No coloured outline or padding around the rectangle.
- Nothing overlaps it. Use magenta only inside this single continuous rectangle.
  Keep the wallpaper, icons, controls, cursor, borders and taskbar free of magenta and pink.

### OUTPUT
One screenshot, nothing else.
```

Distribuisci le 40 immagini B su almeno 12 pratiche diverse e tutti gli step indicati sopra. Includi almeno 3 esempi per ciascuno dei quattro stati di Gestione Fidi.

Per ogni cornice B:

1. Trova i pixel entro ±10 per canale da `#FF00FF`: deve esserci un solo componente, rettangolare (riempimento oltre il 98 % del suo riquadro), largo almeno 900 pixel. Registra il riquadro interno `viewport_box = [x0, y0, x1, y1]` con destra e basso esclusi. La misura in pixel è `(x1 − x0) × (y1 − y0)`. Non allargarlo per coprire aloni.
2. Cattura l'emulatore **nativamente a quella misura**: viewport CSS = lato del riquadro diviso `ui_scale/100`, `deviceScaleFactor` = `ui_scale/100`, stessa attesa di `waitStep`. Per questo lotto usa lo zoom `native` sotto i 1700 pixel CSS di larghezza e `1.242` da 1700 in su. Non ridimensionare la pagina. Se l’arrotondamento lascia un pixel mancante, ricattura arrotondando il lato CSS per eccesso. Limita la cattura alla misura richiesta, con al massimo un pixel eccedente da escludere a destra o in basso. Scarta se la misura resta diversa.
3. Per gli step 6–8, prima di acquisire il PNG porta `#pd-tip` in vista come in `capture_training_archive.cjs` (`scrollIntoViewIfNeeded`, `offScreenBox`). Attendi che la posizione si stabilizzi e verifica che il tooltip dello step inizi nel viewport e sia visibile in tutta la sua altezza. Un tooltip fuori campo rende la cattura non valida.
4. Incolla 1:1 in `(x0, y0)`. Conserva anche il margine a destra della barra di scorrimento se è nella cattura nativa.
5. Pulisci solo i 6 px esterni del riquadro. Oltre al magenta entro ±60 per canale, individua le frange rosa lungo il bordo (`min(R, B) − G ≥ 45` e `|R − B| < 60`, canali a 8 bit). Per ogni residuo usa il primo pixel pulito della cornice verso l’esterno, saltando anche le frange. Se il lato arriva al limite dello schermo, cerca il campione lungo lo stesso bordo. Se manca, scarta la cornice. Non modificare la pagina. Confronta il risultato con la cornice originale fuori dalla fascia e ricontrolla entrambe le soglie nel PNG finale.

### Modalità A (6)

Allega uno screenshot nativo dell'emulatore (pratica `sintetica`) e usa:

```text
### TASK
Place the attached web page screenshot inside a realistic Windows desktop, as the page shown in the
foreground program window. Keep the page's layout, colours, table structure, field labels and the
position of every element exactly as in the attachment; only its overall size may change to fit the window.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program: {container}, window state {window_state}. {window_controls}
- Other visible elements: {occlusion}.

### OUTPUT
One screenshot, nothing else.
```

Nel manifest: `"testo_affidabile": false` e `"fase": null`, perché il modello altera il testo piccolo.

### Modalità C (24)

```text
### TASK
Generate a Windows desktop screenshot whose foreground window is a 5250 terminal emulator connected
to an IBM i (AS/400) system, showing the screen described below.

### TERMINAL
- Emulator program: {emulator}, window state {window_state}, theme {term_theme}.
- Screen size: {grid} character grid, monospaced font, every row aligned on the grid,
  no proportional text inside the terminal area.
- Colour use: green for normal text, white for headings, blue for column headers,
  underlined fields for input, red for error messages.
- Status line at the bottom of the emulator window: "{status_line}".

### SCREEN CONTENT (top to bottom)
{screen_rows}

### DESKTOP
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Other visible elements: {occlusion}.

### OUTPUT
One screenshot, nothing else.
```

`screen_rows` descrive la schermata riga per riga («Row 1: left "FIDI01M", centre "MENU FIDI E GARANZIE", right "15/12/26"»), con contenuti inventati. Quattro schermate per ciascun tipo di `pagina`: `sign_on` (Utente, Parola d'ordine), `menu_principale` (MAIN, «Selezione o comando ===>»), `menu_banca` (8–15 opzioni numerate), `lista_subfile` (colonne Opz, NDG, Nominativo, Rapporto, Importo, Stato; «Altro...» in basso), `dettaglio` (etichette seguite da «. . . :» e valore), `errore` (una delle precedenti con messaggio rosso all'ultima riga). `emulator`: IBM i Access Client Solutions, IBM Personal Communications, Mocha TN5250, tn5250j, emulatore 5250 web in una scheda del browser. `grid`: «24 x 80» in 18 immagini, «27 x 132» in 6. `term_theme`: nero con verde, nero con bianco, tema chiaro.

### Modalità D (30)

```text
### TASK
Generate a Windows desktop screenshot showing {app_content}. Foreground program: {app}.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program window state: {window_state}. Other visible elements: {occlusion}.

### OUTPUT
One screenshot, nothing else.
```

Per il desktop vuoto usa `No open windows, only desktop icons and the configured taskbar` come contenuto. Ometti la frase sul programma e la riga sullo stato della finestra.

Cinque immagini per ciascuno: Microsoft Word (relazione istruttoria, lettera, verbale), Microsoft Excel (elenco pratiche, scadenzario), Outlook (posta in arrivo, messaggio aperto), visualizzatore PDF (cedolino, visura, contratto), Esplora file o desktop vuoto, sito web non bancario dentro un browser (notizie, catasto, mappe). In almeno 8 immagini il contenuto nomina pratiche, NDG o fidi: sono i distrattori più utili.

### Parametri

| Parametro | Valori |
|---|---|
| `aspect_ratio` | 16:9 in 60 immagini, poi 3:2, 21:9, 4:3, 5:4 |
| `ui_scale` | 125, 150, 175 |
| `os_theme` | Windows 11 chiaro, Windows 11 scuro, Windows 10 chiaro, Windows Server 2019 |
| `taskbar` | in basso, in alto, a sinistra, nascosta; 3–12 icone; orologio in italiano |
| `container` (A e B) | Chrome, Edge, Firefox, Edge in modalità Internet Explorer, finestra pubblicata di Citrix Workspace, sessione RDP con barra di connessione in alto, app web installata senza barra degli indirizzi |
| `browser_extras` | 1–14 schede, barra dei preferiti sì o no, pannello laterale aperto sì o no, barra di avviso gialla sì o no |
| `window_state` | massimizzata, metà schermo affiancata, finestra libera tra il 55 e il 95 % dello schermo |
| `occlusion` | nessuna in 60 immagini, poi notifica di Windows in un angolo, finestra di Teams o Outlook su un angolo del desktop, seconda finestra visibile dietro |
| `wallpaper` | tinta unita, fotografia di paesaggio, sfondo predefinito di Windows |
| `tab_title` | «Nuova PEF», «PEF 3.0 - Gestione Pratica», «BSpace» |

## Autorità e ambito

- Durante la generazione scrivi solo nella cartella di lavoro sotto `outputs\` (per il primo lancio era `outputs\nano-banana-lotto-01\`). La pubblicazione delle sole accettate è un'operazione distinta.
- Avvia l'emulatore locale senza `--include-reference` e fermalo alla fine.
- Alla generazione d'immagini mandi solo i prompt e, per la modalità A, screenshot dell'emulatore di pratiche `sintetica`. Non mandare mai nulla di `data\dataset` né altri screenshot reali.
- Tetto di 170 richieste di generazione in tutto, inclusi tentativi falliti e prova iniziale. Prima di ogni invio salva numero progressivo, posizione nel piano, tentativo e seme. Registra poi l’esito anche per errori senza immagine, inclusi gli HTTP 429. Se raggiungi il limite, fermati e consegna quello che c'è.
- Se il servizio segnala quota esaurita, interrompi le generazioni, verifica quanto già prodotto e consegna il lotto parziale. Nel rapporto separa le richieste senza immagine dagli scarti e indica posizione e tentativo da riprendere. Alla ripresa confronta il piano con gli esiti salvati prima di richiamare il generatore. Salta le posizioni già accettate e conserva il conteggio delle richieste.

## Verifica

Un'immagine è accettata solo se passa tutti i controlli della sua modalità:

| Controllo | Modalità | Criterio |
|---|---|---|
| Misura | tutte | lato lungo di almeno 2000 pixel (oppure risoluzione nativa sotto 2K dopo la prova di ingresso) e rapporto d'aspetto entro il 2 % da quello chiesto |
| Doppioni | tutte | distanza pHash maggiore di 4 da ogni immagine già accettata |
| Riquadro | B | un solo rettangolo magenta, come al punto 1 della modalità B |
| Incolla | B | Confronta il PNG salvato con la cattura nativa nel riquadro. Devono coincidere dimensioni e pixel RGB. Verifica zero pixel magenta entro ±60 e ispeziona i quattro lati al 100 % rispetto alla cornice originale. Scarta se resta un filetto rosa o la pagina invade la cornice. |
| Contenitore | tutte | Confronta la finestra in primo piano con `container` e `window_state`. Verifica i controlli del browser, la barra della sessione o il titolo del programma. L’icona sulla barra di Windows da sola non basta. Per il desktop vuoto verifica che non ci siano finestre aperte. Scrivi `"container_verificato": true` solo dopo la conferma visiva. Scarta i casi discordanti o non distinguibili. |
| Stato finestra | con finestra | Per una massimizzata ispeziona tutti e quattro i lati fino alla barra di Windows. Scarta se affiora lo sfondo o una finestra sottostante. Per una PWA scarta anche una sola riga con l’indirizzo sopra il contenuto. |
| Vista | A e B | l'OCR legge sull'immagine finale l'etichetta fissa della vista («Elenco Pratiche», «Elenco Soggetti», «Gestione Fidi e Garanzie», «Nota della richiesta»). Per B agli step 6–8 verifica anche il tooltip nel PNG finale. |
| Terminale | C | l'OCR legge il titolo della schermata e la riga dei tasti funzione. Verifica l’assenza di marcatori PEF e, per `errore`, la presenza del messaggio rosso in fondo alla griglia |
| Programma | D | L’OCR legge il titolo richiesto del documento, foglio, messaggio, cartella o sito. Sul desktop vuoto vale il controllo visivo della scena. |

Un'immagine scartata va in `scarti\` con il motivo e si rigenera con un seme nuovo, al massimo due volte per posto salvo autorizzazione esplicita, sempre entro il tetto complessivo. Mantieni il vincolo del componente unico anche per pochi pixel isolati. Se il difetto riguarda solo la cattura o l’incolla, prima dello scarto riprova una volta con la stessa cornice e gli stessi parametri, senza richiamare il generatore.

## Artefatti richiesti

- `immagini\NNN.png`: le 100 accettate.
- `cornici\`: per la modalità B, la cornice originale del modello prima dell'incolla.
- `scarti\`: le immagini scartate.
- `manifest.jsonl`, una riga per immagine generata, accettata o no:

```json
{"file": "immagini/017.png", "seed": 17, "strumento": "<strumento>", "modello": "<id vero>",
 "provenienza": "genai", "ruolo_pratica": "sintetica", "prompt_sha256": "<SHA-256 del prompt UTF-8>",
 "modalita": "B", "applicativo": "pef",
 "pagina": "gestione_fidi", "vista": "s7", "fase": "istruttoria", "pratica_emulatore": "sim-041",
 "container": "citrix_workspace", "container_verificato": true, "window_state": "finestra_libera",
 "ui_scale": 150, "aspect_ratio": "16:9", "dimensione": [2752, 1536], "viewport_box": [312, 148, 2540, 1412],
 "testo_affidabile": true, "prompt": "<testo completo>", "accettata": true, "motivo_scarto": null}
```

  `applicativo` è uno fra `pef`, `as400`, `word`, `excel`, `outlook`, `pdf_viewer`, `esplora_file`, `sito_esterno`, `desktop_vuoto`. `fase` si ricava dal navigatore dell'emulatore solo per la modalità B. Registra il ruolo restituito dall’emulatore, oppure `null` se non c'è una pratica. Non dedurre il ruolo di addestramento dal prefisso `sim-`. Per le nuove richieste calcola l'hash del prompt completo inviato. Conserva lo storico indicando i campi non disponibili.
- `indice.html`: miniature di tutte le accettate con modalità, applicativo, pagina e contenitore sotto ciascuna, per il controllo a occhio del contenitore.
- `rapporto.md`: accettate e scartate per modalità, motivi di scarto contati, parametri che falliscono più spesso, numero di richieste fatte. Indica le dimensioni effettive e i rapporti mancanti. Separa gli esiti dei controlli di incolla, tooltip e contenitore.

## Regole di arresto

- **Prova di ingresso:** genera prima una sola cornice B. Se il lato lungo è sotto i 2000 pixel anche dopo averlo chiesto nel prompt, registra l’esito sotto 2K per questa esecuzione. Scrivi il limite in testa al rapporto. Per ogni rapporto d’aspetto usa la risoluzione nativa restituita e `ui_scale` 100 per tutte le immagini. In B usa solo finestre massimizzate o libere oltre l’85 % dello schermo. La larghezza minima del riquadro scende da 900 a 600 px.
- **Dopo le prime 12 immagini** (3 per modalità): se una modalità ha più di metà scarti, fermala, continua con le altre e dillo nel rapporto.
- Emulatore non raggiungibile, OCR non avviabile o generazione d'immagini nativa assente: stato `bloccato`, con il comando e l'errore esatti.

## Risposta finale

Stato (`completo` con 100 accettate, `incompleto` con il numero raggiunto, `bloccato` con la causa), tabella accettate e scartate per modalità, i tre motivi di scarto più frequenti, i percorsi di `rapporto.md` e `indice.html`, e le cose che hai visto ma non hai potuto verificare in automatico.
