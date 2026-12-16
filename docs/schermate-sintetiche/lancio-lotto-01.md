Esegui questo compito nel repository `D:\Projects\MOL-BPER-OCR`. Ispeziona le evidenze, genera il lotto, verifica ogni immagine e crea tutti gli artefatti richiesti. Non fermarti a un piano.

# Lotto 01: 100 schermate sintetiche di desktop con Nano Banana

## Risultato

In `outputs\nano-banana-lotto-01\` ci sono 100 schermate di desktop accettate, ognuna con la sua riga di manifest, più gli scarti con il motivo, un rapporto e una pagina di controllo a occhio. Le schermate servono a misurare il riconoscimento di applicativo, pagina e fase dell'edge-agent dentro contenitori diversi. Non entrano in nessun dataset dei modelli finché un ADR non lo decide (oggi vale l'ADR 0044).

Composizione delle 100 accettate:

| Modalità | Quante | Contenuto |
|---|---:|---|
| B | 40 | cornice disegnata dal modello, pagina PEF incollata dall'emulatore |
| A | 6 | pagina PEF ridisegnata dal modello a partire da uno screenshot dell'emulatore |
| C | 24 | terminale AS/400 5250 |
| D | 30 | altri programmi e desktop vuoto |

## Evidenze da leggere prima

- `outputs\nano-banana-pilot\`: immagini, `manifest.jsonl`, `pilot_metrics.json` e gli script del pilota del 15/12/2026. Riusa lo stesso OCR (rilevatore `PP-OCRv6_det_small.onnx` e lettore `models\ocria-nano-rec\rec_latin.onnx` in `.venv-ocr`) e gli script che già funzionano.
- `bper-emulator\capture_window_sizes.cjs` e `capture_training_archive.cjs` (`waitStep`): come si apre una pratica su una vista (`?practice=<chiave>&loading=off#<step>`) e quando la pagina è pronta. Gli step sono 1 Elenco, 4 Soggetti, 5–8 Gestione Fidi nei suoi quattro stati, 9 Note.
- `docs\adr\0044-corpus-emulatore-hd.md` e `0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md`.

## Lavoro richiesto

### Chi genera le immagini

Ogni immagine è generata dalla generazione d'immagini nativa dell'ambiente in cui stai girando: Gemini (Nano Banana), oppure lo strumento di image generation già incluso nel tuo harness, per esempio quello di Codex. Non usare altri servizi, altre API, modelli locali (Llama, Stable Diffusion e simili) o altri modelli d'immagine, e non disegnare cornici, desktop o terminali con codice (Pillow, HTML reso in un browser, SVG) al posto della generazione. Il codice locale serve solo a tre cose: catturare la pagina dall'emulatore, incollarla nel riquadro magenta della modalità B e controllare le immagini. Se il tuo ambiente non ha una generazione d'immagini nativa, lo stato è `bloccato`.

### Per tutte le immagini

1. Chiedi il taglio **2K** e il rapporto d'aspetto del parametro: con l'opzione dello strumento se esiste, altrimenti scrivendolo nel prompt. Nel manifest scrivi il nome vero dello strumento e del modello usati.
2. Ogni immagine ha un seme e un insieme di parametri estratti dalla tabella più sotto. Con lo stesso seme si ricostruisce lo stesso prompt.
3. Anteponi a ogni prompt questo blocco:

```text
### ROLE
You produce photorealistic, pixel-accurate screenshots of an Italian bank employee's Windows desktop,
used as test data for a screen-recognition model.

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
- Aspect ratio: {aspect_ratio}.
```

### Modalità B (40)

Prompt:

```text
### TASK
Generate a Windows desktop screenshot in which the web page area of one program window is a single
flat rectangle filled with pure magenta #FF00FF, with sharp edges and no text, shadow or gradient inside it.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program in the foreground: {container}, window state {window_state}, {browser_extras}.
- The active tab title reads "{tab_title}" and the address bar shows "pef.intranet.local/nuovapef/pratica".
- Other visible elements: {occlusion}.

### MAGENTA AREA
- It covers exactly the page viewport of the foreground window: below the program's toolbars,
  above any status bar, between any side panels.
- Nothing overlaps it.

### OUTPUT
One screenshot, nothing else.
```

Poi, per ogni cornice accettata:

1. Trova i pixel entro ±10 per canale da `#FF00FF`: deve esserci un solo componente, rettangolare (riempimento oltre il 98 % del suo riquadro), largo almeno 900 pixel. Quel riquadro è `viewport_box`.
2. Cattura l'emulatore **nativamente a quella misura**: viewport CSS = lato del riquadro diviso `ui_scale/100`, `deviceScaleFactor` = `ui_scale/100`, stessa attesa di `waitStep`. Usa lo zoom `native` sotto i 1700 pixel CSS di larghezza e `1.242` da 1700 in su, come i valori predefiniti di `capture_window_sizes.cjs`. Non ridimensionare mai uno screenshot: se per l'arrotondamento manca o avanza un pixel, ritaglia o ripeti l'ultima riga.
3. Incolla la cattura sul riquadro 1:1. Dopo l'incolla sostituisci ogni pixel entro ±60 da `#FF00FF` rimasto sul bordo con il colore del pixel vicino fuori dal riquadro: nell'immagine finale i pixel magenta sono zero.
4. Usa solo pratiche di ruolo `sintetica` da `/api/practices.json`, almeno 12 diverse, e tutti gli step disponibili, con i quattro stati di Gestione Fidi rappresentati almeno 3 volte ciascuno.

### Modalità A (6)

Allega uno screenshot nativo dell'emulatore (pratica `sintetica`) e usa:

```text
### TASK
Place the attached web page screenshot inside a realistic Windows desktop, as the page shown in the
foreground program window. Keep the page's layout, colours, table structure, field labels and the
position of every element exactly as in the attachment; only its overall size may change to fit the window.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program: {container}, window state {window_state}, {browser_extras}.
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
Generate a Windows desktop screenshot whose foreground program is {app}, showing {app_content}.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program window state: {window_state}. Other visible elements: {occlusion}.

### OUTPUT
One screenshot, nothing else.
```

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

- Scrivi solo sotto `outputs\nano-banana-lotto-01\` (cartella ignorata da git). Non modificare file del repository e non fare commit.
- Avvia l'emulatore locale senza `--include-reference` e fermalo alla fine.
- Alla generazione d'immagini mandi solo i prompt e, per la modalità A, screenshot dell'emulatore di pratiche `sintetica`. Non mandare mai nulla di `data\dataset` né altri screenshot reali.
- Tetto di 170 richieste di generazione in tutto. Se lo raggiungi, fermati e consegna quello che c'è.

## Verifica

Un'immagine è accettata solo se passa tutti i controlli della sua modalità:

| Controllo | Modalità | Criterio |
|---|---|---|
| Misura | tutte | lato lungo di almeno 2000 pixel (o la misura fissa dello strumento, vedi regole di arresto) e rapporto d'aspetto entro il 2 % da quello chiesto |
| Doppioni | tutte | distanza pHash maggiore di 4 da ogni immagine già accettata |
| Riquadro | B | un solo rettangolo magenta, come al punto 1 della modalità B |
| Incolla | B | zero pixel magenta nell'immagine finale; la cattura ha la misura del riquadro |
| Vista | A e B | l'OCR legge sull'immagine finale l'etichetta fissa della vista («Elenco Pratiche», «Elenco Soggetti», «Gestione Fidi e Garanzie», «Nota della richiesta») |
| Terminale | C | l'OCR legge il titolo della schermata e la riga dei tasti funzione; nessun marcatore PEF |
| Programma | D | l'OCR legge il titolo del documento o del foglio chiesto |

Un'immagine scartata va in `scarti\` con il motivo e si rigenera con un seme nuovo, al massimo due volte per posto.

## Artefatti richiesti

- `immagini\NNN.png`: le 100 accettate.
- `cornici\`: per la modalità B, la cornice originale del modello prima dell'incolla.
- `scarti\`: le immagini scartate.
- `manifest.jsonl`, una riga per immagine generata, accettata o no:

```json
{"file": "immagini/017.png", "seed": 17, "modello": "<id vero>", "modalita": "B", "applicativo": "pef",
 "pagina": "gestione_fidi", "vista": "s7", "fase": "istruttoria", "pratica_emulatore": "sim-041",
 "container": "citrix_workspace", "container_verificato": false, "window_state": "finestra_libera",
 "ui_scale": 150, "aspect_ratio": "16:9", "dimensione": [2752, 1536], "viewport_box": [312, 148, 2540, 1412],
 "testo_affidabile": true, "prompt": "<testo completo>", "accettata": true, "motivo_scarto": null}
```

  `applicativo` è uno fra `pef`, `as400`, `word`, `excel`, `outlook`, `pdf_viewer`, `esplora_file`, `sito_esterno`, `desktop_vuoto`. `fase` si ricava dal navigatore dell'emulatore solo per la modalità B.
- `indice.html`: miniature di tutte le accettate con modalità, applicativo, pagina e contenitore sotto ciascuna, per il controllo a occhio del contenitore.
- `rapporto.md`: accettate e scartate per modalità, motivi di scarto contati, parametri che falliscono più spesso, numero di richieste fatte.

## Regole di arresto

- **Prova di ingresso:** genera prima una sola cornice B. Se il lato lungo è sotto i 2000 pixel anche dopo averlo chiesto nel prompt, lo strumento ha una misura fissa: prosegui a quella misura con `ui_scale` 100 per tutte le immagini, in modalità B solo finestre massimizzate o libere oltre l'85 % dello schermo, riquadro magenta largo almeno 600 pixel, e scrivi il limite in testa al rapporto.
- **Dopo le prime 12 immagini** (3 per modalità): se una modalità ha più di metà scarti, fermala, continua con le altre e dillo nel rapporto.
- Emulatore non raggiungibile, OCR non avviabile o generazione d'immagini nativa assente: stato `bloccato`, con il comando e l'errore esatti.

## Risposta finale

Stato (`completo` con 100 accettate, `incompleto` con il numero raggiunto, `bloccato` con la causa), tabella accettate e scartate per modalità, i tre motivi di scarto più frequenti, i percorsi di `rapporto.md` e `indice.html`, e le cose che hai visto ma non hai potuto verificare in automatico.
