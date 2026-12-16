# Prompt per Nano Banana: schermate sintetiche di desktop multi-applicativo

Scopo: produrre centinaia o migliaia di schermate di desktop varie (PEF dentro cornici diverse, terminali
AS/400 5250, Word e altri programmi) per misurare e addestrare il riconoscimento a tre livelli
**applicativo → pagina → fase** dell'edge-agent.

Versione 1.1, 15/12/2026 (corretta dopo il pilota di 8 immagini, sezione 10). Modello di riferimento: Nano Banana 2 (Gemini 3.1 Flash Image) o Nano Banana Pro
(Gemini 3 Pro Image), via Gemini API. Verificare nomi e limiti nella [documentazione ufficiale](https://ai.google.dev/gemini-api/docs/image-generation)
prima del lancio: le fonti trovate non concordano su quali modelli siano correnti.

> **Aggiornamento del 16/12/2026.** I modelli di prompt definitivi, con le correzioni del pilota già dentro
> (taglio 2K, scala del display, tolleranza sul magenta, cattura nativa, lingua italiana), sono in
> [`lancio-lotto-01.md`](lancio-lotto-01.md): è il testo da incollare nell'agente sul PC per generare il lotto da 100.
> [`prompt-singoli.md`](prompt-singoli.md) contiene quattro prompt già compilati da incollare a mano in Gemini.
> Dove questo file e `lancio-lotto-01.md` differiscono, vale il secondo. Qui restano le ragioni, le fonti
> AS/400 e l'esito del pilota.

---

## 0. Da leggere prima di generare (vincoli che decidono come usare le immagini)

1. **Niente dati reali su un servizio esterno.** Le 240 schermate di `data/dataset` sono pratiche bancarie
   reali (nomi, NDG, importi, note). Caricarle su Gemini le porta fuori dalla banca: segreto bancario,
   GDPR e contratto con il cliente. Con l'API a pagamento Google dichiara di non addestrare sui dati, ma il
   trasferimento avviene comunque; con l'app Gemini gratuita i contenuti possono essere rivisti e usati.
   **Come immagini di partenza usare solo l'emulatore** (`bper-emulator`, pratiche `sim-*`), mai con
   `--include-reference` (aggiunge la pratica reale e la Scheda Privati di un cliente vero).
2. **Le pratiche con ruolo `test` non si usano mai**, neppure come riferimento visivo (ADR 0027).
3. **Oggi l'ADR 0044 ammette nei dataset dei modelli solo PNG nativi dell'emulatore.** Le immagini generate
   qui non possono entrare in addestramento, controllo o test senza un nuovo ADR che lo decida. Proposta per
   quell'ADR: un corpus separato con provenienza `genai`, usato per (a) la classe **applicativo** e i
   **distrattori** (AS/400, Word, altri siti), (b) una prova di robustezza su cornici e desktop. La lettura
   dei campi (OCR + LiLT) resta sull'emulatore: Nano Banana riscrive il testo e sbaglia cifre e lettere,
   quindi un'immagine generata non può fare da verità per un valore.
4. **L'etichetta viene dai parametri del prompt, non dall'immagine.** Ogni immagine accettata ha una riga
   di manifest (sezione 8). Un'immagine in cui il contenuto non corrisponde ai parametri si scarta, non si
   rietichetta.
5. **Dimensioni.** Il modello esce solo in rapporti fissi (1:1, 4:3, 3:2, 16:9, 21:9, ...) e in tagli
   1K/2K/4K. La varietà di "risoluzione e finestra" va quindi messa **nel contenuto** (finestra non
   massimizzata, scala di Windows 100–175 %, monitor ultrawide) e non ottenuta ridimensionando a posteriori
   (regola dell'ADR 0049 per le schermate).

### Quale modalità usare per cosa

| Obiettivo | Modalità consigliata | Perché |
|---|---|---|
| PEF in cornici e desktop diversi, con etichetta di vista esatta | **B: cornice generata + incolla deterministica** | i pixel della PEF restano quelli nativi dell'emulatore; il modello disegna solo ciò che sta intorno |
| PEF "rielaborata" (temi, zoom, sfocature, finestre sovrapposte) | A: modifica da riferimento | più varietà, ma il testo cambia: solo per il livello applicativo e la pagina |
| AS/400 5250 | C, oppure cattura vera (sezione 7) | la griglia 24×80 generata spesso si deforma; le catture da emulatore 5250 sono più fedeli |
| Word, Excel, Outlook, altri siti, desktop vuoti | D | distrattori e classe "altro applicativo" |

---

## 1. Blocco comune (da anteporre a ogni prompt)

I prompt sono in inglese perché il modello li segue con più precisione; le scritte sullo schermo restano in
italiano e vanno sempre tra virgolette, come chiede la guida di Google per il testo nell'immagine.

```text
### ROLE
You produce photorealistic, pixel-accurate screenshots of an Italian bank employee's Windows desktop,
used as test data for a screen-recognition model.

### GLOBAL RULES
- Output one full-screen screenshot, as captured by the operating system: no photo of a monitor,
  no device mockup, no perspective, no reflections, no hands, no watermark, no caption.
- Render all UI text crisp and legible at native resolution, in the fonts the named program really uses
  (Segoe UI for Windows chrome, the program's own fonts inside it).
- Operating system and every program are in Italian: menus, toolbars, notification bars, tooltips.
- Every person name, tax code, account number and amount on screen is fictional; use plausible
  Italian names and numbers, never a real company's customer data.
- Keep the exact on-screen strings given in quotes, spelled exactly as written.
- Aspect ratio: {aspect_ratio}. Windows display scaling: {ui_scale}%.
```

---

## 2. Spazio dei parametri

Campionare ogni immagine estraendo un valore per riga. I valori tra parentesi quadre sono liste da
estendere; tenere un seme per immagine per poterla rigenerare.

| Parametro | Valori |
|---|---|
| `aspect_ratio` | 16:9 (60 %), 16:10 resa come 3:2, 21:9, 4:3, 5:4 |
| `ui_scale` | 100, 125, 150, 175 |
| `os_theme` | Windows 11 chiaro, Windows 11 scuro, Windows 10 chiaro, Windows Server 2019 |
| `taskbar` | in basso, in alto, a sinistra, nascosta; con 3–12 icone; orologio in italiano |
| `container` | Chrome, Edge, Firefox, Edge in modalità IE, Citrix Workspace (finestra pubblicata), sessione RDP/VDI con barra blu in alto, app web installata senza barra degli indirizzi |
| `browser_extras` | 1–14 schede, barra dei preferiti sì/no, pannello laterale (Copilot, download, preferiti) aperto sì/no, zoom 67–150 %, barra di avviso gialla |
| `window_state` | massimizzata, metà schermo (Snap), finestra libera 40–95 % dello schermo, due monitor affiancati in uno screenshot 32:9 resa come 21:9 |
| `occlusion` | nessuna, notifica di Windows in basso a destra, Teams/Outlook che copre fino al 30 % in un angolo, menu contestuale aperto, finestra di dialogo di salvataggio |
| `wallpaper` | tinta unita aziendale, foto paesaggio, sfondo predefinito Windows |
| `degrade` (solo modalità A) | nessuno, compressione JPEG visibile, leggera sfocatura da VDI, banding di colore a 16 bit |
| `applicativo` | `pef`, `scheda_privati`, `as400`, `word`, `excel`, `outlook`, `pdf_viewer`, `esplora_file`, `intranet`, `sito_esterno`, `desktop_vuoto` |
| `pagina` / `vista` | per `pef`: le 9 viste del catalogo più Home, Ricerca Pratica, Gestione Documentale, Note a Istruttoria; per `as400`: sezione 5 |

Quote suggerite per un primo lotto di 2.000 immagini: 40 % PEF e Scheda Privati (modalità B), 25 % AS/400,
25 % altri applicativi, 10 % desktop con più finestre dove l'applicativo in primo piano è uno dei precedenti.

---

## 3. Modalità B: cornice generata + PEF incollata (consigliata per la PEF)

Il modello disegna desktop e contenitore e lascia un rettangolo di colore pieno dove andrà il contenuto.
Uno script incolla poi lo screenshot nativo dell'emulatore in quel rettangolo, scalandolo solo se la
finestra è più piccola, e scrive il manifest con le coordinate. Il rettangolo si trova cercando il colore
`#FF00FF`.

```text
### TASK
Generate a Windows desktop screenshot in which the web page area of one program window is a single
flat rectangle filled with pure magenta #FF00FF, with sharp edges and no text, shadow or gradient inside it.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}.
- Program in the foreground: {container}, window state {window_state}, {browser_extras}.
- The active tab title reads "{tab_title}" and the address bar shows "{fake_url}".
- Other visible elements: {occlusion}.

### MAGENTA AREA
- It covers exactly the page viewport of the foreground window: below the browser toolbar,
  above any status bar, between any side panels.
- Nothing overlaps it except: {occlusion_over_viewport}.

### OUTPUT
One screenshot, aspect ratio {aspect_ratio}, nothing else.
```

Valori di esempio: `tab_title` = "Nuova PEF", "PEF 3.0 - Gestione Pratica", "BSpace";
`fake_url` = un indirizzo inventato del tipo "pef.intranet.local/nuovapef/pratica" (mai l'indirizzo vero
della banca). `occlusion_over_viewport` = "nothing" nel 70 % dei casi.

Controllo automatico dopo la generazione (corretto dopo il pilota, sezione 10): il modello restituisce un
JPEG, quindi il magenta non è mai `#FF00FF` esatto. Cercare i pixel entro ±35 per canale da `#FF00FF`: un
solo componente, rettangolare (riempimento > 98 % del suo riquadro), largo almeno 600 pixel. Altrimenti
scartare. Lo stesso riquadro va nel manifest come `viewport_box` e va usato per l'incolla.

Incolla (corretta dopo il pilota): **prima** si misura il riquadro magenta, **poi** si cattura l'emulatore
nativamente con il viewport di quella stessa larghezza e altezza (`capture_window_sizes.cjs`) e lo si
incolla 1:1. Non si rimpicciolisce uno screenshot già fatto: lascia una fascia bianca o taglia la pagina,
rende il testo più piccolo del vero ed è vietato dall'ADR 0049.

---

## 4. Modalità A: PEF rielaborata da riferimento

Immagini di partenza: 1–3 screenshot nativi dell'emulatore della stessa vista (pratiche `sim-*` del ruolo
addestramento del corpus emulatore). Serve per varietà di aspetto; l'etichetta valida è solo
`applicativo` + `pagina`, non i campi.

```text
### TASK
Place the attached web page screenshot inside a realistic Windows desktop, as the page shown in the
foreground program window. Keep the page's layout, colours, table structure, field labels and the
position of every element exactly as in the attachment; only its overall size may change to fit the window.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}, scaling {ui_scale}%.
- Program: {container}, window state {window_state}, {browser_extras}.
- Other visible elements: {occlusion}.
- Image quality: {degrade}.

### INPUT
Attached image 1: the page to show, view "{vista}" of the application "Nuova PEF".

### OUTPUT
One screenshot, aspect ratio {aspect_ratio}, nothing else.
```

Scarto manuale o automatico: se una delle etichette fisse della vista (per esempio "Elenco Soggetti",
"Gestione Fidi e Garanzie", "Note da Richiesta") non si legge con l'OCR del desktop, l'immagine esce.

---

## 5. Modalità C: terminale AS/400 (IBM i, 5250)

Le schermate 5250 sono una griglia fissa di 24 righe × 80 colonne (oppure 27 × 132), testo monospazio
verde, bianco, azzurro, rosso e giallo su nero, campi di immissione sottolineati, tasti funzione in basso,
riga messaggi all'ultima riga. Il prompt descrive la schermata riga per riga perché il modello rispetti la
griglia.

```text
### TASK
Generate a Windows desktop screenshot whose foreground window is a 5250 terminal emulator connected
to an IBM i (AS/400) system, showing the screen described below.

### TERMINAL
- Emulator program: {emulator}, window state {window_state}, theme {term_theme}.
- Screen size: {grid} character grid, monospaced font, every row aligned on the grid,
  no proportional text inside the terminal area.
- Colour use: green for normal text, white or high-intensity for headings, blue for column headers,
  underlined fields for input, red for error messages.
- Status line at the bottom of the emulator window: "{status_line}".

### SCREEN CONTENT (top to bottom)
{screen_rows}

### DESKTOP
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}, scaling {ui_scale}%.
- Other visible elements: {occlusion}.

### OUTPUT
One screenshot, aspect ratio {aspect_ratio}, nothing else.
```

Valori:

- `emulator`: IBM i Access Client Solutions (ACS) 5250, IBM Personal Communications, Mocha TN5250,
  tn5250j, un emulatore 5250 web dentro una scheda del browser, Rumba.
- `term_theme`: classico nero/verde, sfondo nero con caratteri bianchi, tema chiaro di ACS.
- `grid`: "24 x 80" (80 %), "27 x 132" (20 %).
- `status_line`: per esempio "MW  A  ...  07/053", "X SYSTEM", "Connesso a 10.0.0.12".

`screen_rows`, tipi di schermata da alternare (inventare i contenuti, mai dati di clienti):

| `pagina` | Contenuto da descrivere in `screen_rows` |
|---|---|
| `sign_on` | "Collegamento", Sistema, Sottosistema, Video; campi "Utente", "Parola d'ordine"; copyright IBM in basso |
| `menu_principale` | "MAIN  Menu principale IBM i", 10 voci numerate, "Selezione o comando ===>", F3=Fine F4=Richiesta F9=Richiamo F12=Annullo |
| `menu_banca` | intestazione "MENU FIDI E GARANZIE" con codice filiale e data, 8–15 opzioni come "1. Interrogazione posizione", "2. Variazione affidamento" |
| `lista_subfile` | "Lavoro con posizioni", righe con Opz, NDG, Nominativo, Rapporto, Importo, Stato; "Altro..." o "Fine" in basso; legenda opzioni in alto (2=Modifica 5=Visualizza) |
| `dettaglio` | scheda di un rapporto: etichette a sinistra seguite da puntini ". . . :" e valori a destra |
| `wrkactjob` / `wrksplf` / `dspmsg` | schermate di sistema standard, utili come pagine "non di processo" |
| `errore` | qualsiasi schermata con messaggio rosso in riga 24 e cursore lampeggiante |

Esempio di `screen_rows` per `menu_banca`:

```text
Row 1: left "FIDI01M", centre "MENU FIDI E GARANZIE", right "15/12/26"
Row 2: left "Filiale 00412", right "12:41:07"
Row 4: "Selezionare una delle seguenti opzioni:"
Rows 6-13: "1. Interrogazione posizione", "2. Variazione affidamento", "3. Garanzie collegate",
           "4. Scadenzario fidi", "5. Stampa delibera", "6. Storico movimenti",
           "7. Anagrafica soggetto", "90. Fine lavoro"
Row 20: "Selezione o comando"
Row 21: "===> " followed by an underlined empty input field
Row 23: "F3=Fine   F4=Richiesta   F9=Richiamo   F12=Annullo"
```

Controllo dopo la generazione: le righe del terminale devono stare in colonna (una retta verticale dal primo
carattere di riga 6 a quello di riga 13). Il modello può sbagliare lettere; per il livello applicativo e
pagina basta, per letture di campi no.

---

## 6. Modalità D: altri applicativi e distrattori

```text
### TASK
Generate a Windows desktop screenshot whose foreground program is {app}, showing {app_content}.

### SCENE
- Operating system: {os_theme}, taskbar {taskbar}, wallpaper {wallpaper}, scaling {ui_scale}%.
- Program window state: {window_state}. Other visible elements: {occlusion}.
- Language of the interface: Italian.

### OUTPUT
One screenshot, aspect ratio {aspect_ratio}, nothing else.
```

| `app` | `app_content` di esempio |
|---|---|
| Microsoft Word | "a 3-page document titled \"Relazione istruttoria mutuo\" with headings, a table of incomes and a signature block, ribbon tab Home selected" |
| Microsoft Excel | "a worksheet named \"Pratiche dicembre\" with 30 rows of practice numbers, dates and amounts, a filtered header row" |
| Outlook classico | "the inbox with 15 emails from colleagues about loan files, reading pane open" |
| Visualizzatore PDF (Edge, Acrobat) | "a scanned Italian payslip, \"Cedolino\", zoom 100 %" |
| Esplora file | "a folder \"Documenti pratica\" with PDF and JPG files in details view" |
| Intranet bancaria inventata | "a corporate portal home page with news tiles and a left menu, branded \"Intranet\" only" |
| Sito esterno | "an Italian news site home page" oppure "a cadastral land registry search form" |
| Desktop vuoto | "no program open, desktop icons on the left" |

Le pagine della **stessa banca ma fuori processo** (Home PEF, Note a Istruttoria, Gestione Documentale,
Recupero Segnalazioni) non vanno generate qui: l'emulatore le riproduce già e vanno incollate in modalità B
con `pagina` = la loro.

---

## 7. AS/400 vere al posto di quelle generate: fonti e licenze

Ricerca del 15/12/2026. Nessun corpus pubblico di schermate 5250 con licenza aperta chiara.

| Fonte | Cosa offre | Licenza / uso |
|---|---|---|
| [AS400-DET, arXiv 2506.13032](https://arxiv.org/abs/2506.13032) | 1.050 schermate IBM i annotate, in parte giapponesi | licenza del dataset non trovata: scrivere agli autori prima di usarlo |
| [PUB400.COM](https://www.itjungle.com/2024/03/04/pub400-your-free-ibm-i-playground/) | server IBM i pubblico gratuito (IBM i 7.5, 5250 su TLS porta 992) | uso didattico, [uso commerciale non ammesso secondo un blog](https://nicklitten.com/free-ibm-as400/): leggere le regole della comunità sul sito e chiedere al gestore |
| [tn5250j](https://tn5250j.github.io/), [tn5250](https://manpages.opensuse.org/Leap-15.6/tn5250/tn5250.1.en.html) | emulatori 5250 open source | catture fatte da noi: nessun problema di licenza sulle immagini, salvo i contenuti del server |
| [Zenodo, Dataset of Images of Screens](https://zenodo.org/records/15353664) | schermate generiche, CC BY 4.0 | non verificato che contenga 5250 |
| Wikipedia / [as400i.com](https://as400i.com/2013/03/07/overview-of-the-green-screen-5250-terminal) | singole immagini di esempio | licenza della singola immagine da verificare; utili solo come riferimento visivo per il prompt |

Raccomandazione: per l'AS/400 la via più fedele è un piccolo **emulatore 5250 nostro** che disegna la griglia
24×80 con testo inventato (come `bper-emulator` per la PEF), catturato a più dimensioni di finestra dentro
cornici di ACS o PCOMM. Le etichette e il testo sono esatti, nessuna licenza da chiarire. Le immagini
generate con la modalità C restano utili per varietà di temi ed emulatori. Prima però bisogna sapere quale
applicativo AS/400 userà davvero il processo: le sue schermate reali sono il riferimento.

---

## 8. Manifest, controlli e lotti

Una riga JSON per immagine accettata (`manifest.jsonl`):

```json
{"file": "genai/000123.png", "seed": 123, "modello": "gemini-3.1-flash-image",
 "modalita": "B", "applicativo": "pef", "pagina": "gestione_fidi", "vista": "tooltip_ipoteca",
 "fase": null, "pratica_emulatore": "sim-041", "ruolo_pratica": "addestramento",
 "container": "edge", "window_state": "snap_sinistra", "ui_scale": 125, "aspect_ratio": "16:9",
 "viewport_box": [312, 148, 1540, 1012], "prompt_sha256": "…", "accettata": true, "motivo_scarto": null}
```

Regole:

1. **Split per sorgente.** Un'immagine generata eredita il ruolo della pratica emulatore che contiene; le
   immagini senza PEF si dividono per seme in blocchi interi, mai la stessa scena in due split.
2. **Doppioni.** Calcolare il pHash (già usato dall'edge-agent) e scartare le immagini a distanza ≤ 4 da
   un'altra.
3. **Controllo umano a campione:** 50 immagini per tipo di `applicativo` per lotto, prima di generarne altre.
4. **Lotti.** Usare la modalità batch della Gemini API (costo ridotto, nessun limite al minuto da gestire).
   Generare 100 immagini, misurare il tasso di scarto, correggere il prompt, poi andare a migliaia.
5. **Misura.** Riportare i risultati per `applicativo`, `container`, `window_state` e `aspect_ratio`, come
   chiede l'ADR 0049 per forme e dimensioni.

## 9. Da provare nel primo lotto

- Se la modalità B lascia davvero un magenta pulito in tutti i contenitori (Citrix e RDP sono i più a rischio).
- Quanto spesso la modalità A altera le etichette fisse delle viste: decide se tenerla.
- Se la griglia 5250 regge a 27 × 132 o va limitata a 24 × 80.
- Se Nano Banana 2 basta o serve Pro per il testo piccolo a scala 100 %.

---

## 10. Esito del pilota del 15/12/2026 (8 immagini, tutte 1344 × 756)

| Modalità | Esito | Cosa si è visto |
|---|---|---|
| B (Edge affiancato, Citrix, RDP con modalità IE) | **funziona**, con due correzioni | un solo rettangolo magenta pulito in tutti e tre i contenitori (riempimento 99,7–100 %), ma mai `#FF00FF` esatto; l'incolla rimpicciolita lascia una fascia bianca (B1) o taglia la pagina (B2, B3) |
| A (Chrome, Edge) | solo per applicativo e pagina | le etichette fisse delle viste si leggono tutte; i valori cambiano: NDG `91000010` → `S1UV0010`, filiale `9102` → `9192` e `3102`, «Banca leader» → «Bence leador», «59 anni» → «59 enni», «Totole garanzie» |
| C (24 × 80 e 27 × 132) | **funziona** | griglia allineata (colonne della lista entro 0,7 px), 26 righe su 27 lette; nessun marcatore PEF trovato |
| D (Excel) | **funziona** | interfaccia italiana credibile, pochi refusi nella barra («Sormtlare testo») |

Correzioni entrate in questa versione o da applicare al prossimo lotto:

1. **Tolleranza sul magenta** e stesso riquadro per manifest e incolla (sezione 3). Nel pilota il manifest
   riportava il riquadro largo e l'incolla usava quello stretto: resta un bordo magenta di 1–3 pixel.
2. **Cattura nativa alla misura del riquadro** al posto del ridimensionamento (sezione 3).
3. **Chiedere il taglio 2K.** A 1344 × 756 le barre del programma occupano fino a un quarto dell'altezza
   (190 pixel su 756 in B3) e alla pagina restano circa 520 pixel, contro i circa 1000 di uno schermo vero.
   Da verificare che a 2K il modello non ingrandisca le barre in proporzione.
4. **Modalità A nel manifest:** aggiungere `"testo_affidabile": false` e lasciare `fase` a `null`, perché la
   fase si legge dal testo che il modello altera.
5. **`modello`** nel manifest deve essere l'identificativo vero del modello usato, non il nome del lotto.
6. **Variare la pratica:** le cinque immagini PEF usano tutte `sim-002`.

Due osservazioni utili al riconoscimento, oltre al corpus:

- Il lettore del desktop (OCRia-nano) sul carattere monospazio del terminale confonde O con 0 e perde
  lettere («ATTIV0», «F12=Annut1o», «0pz»), anche se l'immagine è scritta giusta. Se uno step sarà su
  AS/400, la lettura del testo andrà misurata a parte.
- Nel foglio Excel compare il marcatore «N. Pratica»: un buon distrattore per le regole di testo, che non
  possono basarsi su una sola parola.

### Secondo giro del pilota (15/12/2026 sera, stesse 8 scene rigenerate)

- **Risolto:** nessun pixel magenta residuo nelle tre immagini B; incolla nativa 1:1 con testo nitido;
  cinque pratiche diverse (`sim-003`, `-005`, `-006`, `-007`, `-008`).
- **Ancora aperto, il più importante:** le immagini sono sempre 1344 × 756. Con la cattura nativa la pagina
  ora è tagliata come in una finestra piccola: in B2 della tabella FIDI si vede solo l'intestazione, in B3 la
  nota si ferma alla sesta riga. La vista si riconosce, ma il contenuto che la distingue (righe, tooltip)
  spesso resta fuori. Serve il taglio 2K prima del lotto da 100.
- **Riquadro dell'incolla:** la pagina esce di 2–3 pixel dalla finestra (B1 a destra, B2 ai lati e sotto).
  Usare il riquadro interno (tolleranza stretta) per incollare e riempire il bordo residuo con il colore
  del pixel vicino.
- **B2:** a destra della barra di scorrimento resta una fascia bianca di circa 45 pixel: controllare che la
  larghezza della cattura sia quella del riquadro.
- **Etichetta `container`:** B1 si chiama «edge» ma la cornice disegnata è quella di Chrome. Il nome del
  contenitore va controllato a occhio nel campione, non dato per buono dal prompt.
- **Lingua:** in B3 la barra della modalità Internet Explorer è in inglese. Aggiunta la riga sull'italiano
  al blocco comune (sezione 1).
- **Modalità A:** i valori grandi ora reggono, il testo piccolo no («Non Dieponibile», «Analizi Soggetti»,
  «Fillare», «BPI Mutuai»). Resta valida solo per applicativo e pagina.
- **C e D:** confermate. Griglia 5250 allineata in entrambe, Excel credibile.
