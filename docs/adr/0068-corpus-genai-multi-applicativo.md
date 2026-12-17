# 0068 — Corpus separato `genai` per riconoscimento multi-applicativo e distrattori

- **Stato:** Accettato
- **Data della decisione:** 2026-12-15
- **Lotto 01:** [ADR 0069](0069-test-robustezza-desktop.md) per il test di robustezza, la tolleranza del riquadro e gli ID modello non esposti.
- **Integra:** [0044](0044-corpus-emulatore-hd.md) (provenienza dei dataset) · [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) (forme e dimensioni di finestra)
- **Specifica operativa:** [Prompt per Nano Banana: schermate sintetiche di desktop multi-applicativo](../schermate-sintetiche/prompt-nano-banana.md)

## Contesto

L'edge-agent deve estendere il riconoscimento ai tre livelli **applicativo → pagina → fase** su desktop
reali con più programmi aperti: PEF dentro contenitori diversi (browser, modalità IE, Citrix Workspace,
sessioni RDP/VDI), terminali AS/400 5250, applicativi Office, visualizzatori PDF, intranet e desktop
vuoti.

L'[ADR 0044](0044-corpus-emulatore-hd.md) ammette nei dataset dei modelli solo PNG nativi dell'emulatore
`bper-emulator`. L'emulatore copre il contenuto web di PEF e Scheda Privati, ma non genera desktop
completi né altri applicativi. Caricare su un modello generativo esterno le 240 schermate reali di
`data/dataset` porterebbe fuori dalla banca dati dei clienti (segreto bancario, GDPR e perimetro
contrattuale). Inoltre, nel pilota del 15 dicembre 2026, le immagini rielaborate da modello generativo
hanno conservato le etichette fisse di pagina ma alterato cifre e testi brevi (NDG, filiali, etichette di
campo).

## Decisione

1. **Corpus separato con provenienza `genai`.** Le schermate generate con modelli di immagine non entrano
   mai nei corpus nativi dell'emulatore (`emulator-hd-v*`, `emulator-shapes-*`). Vivono in un corpus
   versionato distinto, con provenienza `genai` dichiarata nel manifest e identificativo reale del modello
   API nel campo `modello`.
2. **Perimetro d'uso consentito e divieto per la lettura dei campi.** Il corpus `genai` serve solo per:
   - addestrare e misurare il livello **applicativo** e il rifiuto dei **distrattori** (AS/400, Word,
     Excel, Outlook, PDF, Esplora file, intranet, siti esterni, desktop vuoti);
   - misurare e rafforzare la robustezza del riconoscimento di **pagina** rispetto a cornici di sistema,
     browser, Citrix, RDP, temi e occlusioni.

   Addestramento, calibrazione, validazione e test di **OCRia-nano e LiLT** restano interamente sui PNG
   nativi dell'emulatore ([0044](0044-corpus-emulatore-hd.md), [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)):
   nessuna immagine generata può fare da verità per un valore estratto.
3. **Zero dati reali e zero pratiche `test` su servizi esterni.** Le schermate di `data/dataset` e le
   esportazioni con `--include-reference` non vengono mai inviate a Gemini né ad altri servizi esterni.
   Come immagini di riferimento o sorgenti di incolla si usano esclusivamente pratiche sintetiche `sim-*`
   dell'emulatore con ruolo `addestramento` (mai pratiche con ruolo `test`, [0027](0027-ogni-pratica-ha-un-ruolo.md)).
4. **Etichette da parametri e regole per modalità.** L'etichetta proviene dai parametri del prompt e mai
   da rietichettatura a posteriori: un output non conforme si scarta. Ogni immagine accettata ha una riga
   in `manifest.jsonl` con `file`, `seed`, `modello`, `modalita`, `applicativo`, `pagina`, `vista`, `fase`,
   `testo_affidabile`, `pratica_emulatore`, `ruolo_pratica`, `container`, `window_state`, `ui_scale`,
   `aspect_ratio`, `viewport_box`, `prompt_sha256`, `accettata` e `motivo_scarto`:
   - **Modalità B (cornice generata + incolla nativa, via principale per PEF e Scheda Privati):**
     rilevare il riquadro magenta con tolleranza ±35 per canale da `#FF00FF` (un solo componente,
     riempimento > 98 %, larghezza ≥ 600 px), includendo l'eventuale bordo sfumato JPEG; usare lo stesso
     riquadro nel manifest (`viewport_box`) e nell'incolla, verificando 0 pixel magenta residui. Prima si
     misura il riquadro, poi si cattura l'emulatore nativamente a quella stessa larghezza e altezza
     (`capture_window_sizes.cjs`) e lo si incolla 1:1 senza ridimensionare ([0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)).
     Nel manifest `"testo_affidabile": true`.
   - **Modalità A (PEF rielaborata da riferimento):** ammessa solo come quota integrativa per applicativo e
     pagina, subordinata al controllo OCR desktop sulle etichette fisse della vista. Nel manifest impone
     `"testo_affidabile": false` e `"fase": null`, perché la fase dipende dal testo che il modello altera.
   - **Modalità C (AS/400 5250) e Modalità D (altri applicativi e distrattori):** ammesse per applicativo,
     pagina e negativi. Se un futuro flusso richiederà lettura dei campi su AS/400, serviranno catture
     native da un emulatore 5250 locale (sezione 7 della specifica), non la Modalità C.
5. **Split per sorgente, deduplicazione e misura per forma.** Un'immagine con PEF eredita il ruolo della
   pratica emulatore inclusa, variando le pratiche; le immagini senza PEF si dividono in blocchi interi per
   seme, mai condividendo la stessa scena tra split. Le immagini a distanza pHash ≤ 4 da un'altra vengono
   scartate. Le metriche si riportano per `applicativo`, `container`, `window_state` e `aspect_ratio`
   ([0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)), tenendo separata la colonna di
   controllo dell'emulatore nativo.

## Alternative scartate

- **Mescolare immagini generate dentro `emulator-hd-v*` o `emulator-shapes-*`.** Contamina la verità dei
  campi e impedisce di distinguere gli errori del modello dagli artefatti del generatore.
- **Usare schermate reali di `data/dataset` come riferimento per Gemini.** Espone dati bancari reali a un
  servizio esterno; escluso per segreto bancario e GDPR.
- **Ridimensionare uno screenshot emulatore fisso nel rettangolo di Modalità B.** Lascia fasce bianche o
  taglia il contenuto, altera la dimensione apparente del testo e viola il divieto di ridimensionamento
  dell'[ADR 0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md).

## Verifica

Il pilota del 15 dicembre 2026 su 8 immagini a `1344 × 756` (pratica sintetica `sim-002`, ruolo
`addestramento`, risultati in `outputs/nano-banana-pilot/`) ha verificato le quattro modalità con l'OCR
offline del desktop (`PP-OCRv6_det_small.onnx` + `OCRia-nano`):

| Modalità | Campione pilota | Esito e misure chiave |
|---|---|---|
| B (Edge affiancato, Citrix, RDP IE-mode) | 3 scene (6 tentativi incl. `v1`/`v2`) | 6/6 con 1 solo rettangolo magenta (riempimento 99,7–100 %, larghezza 665–1344 px) usando tolleranza ±35; 0/3 con `#FF00FF` esatto; estendendo il box sul bordo sfumato restano 0 px magenta dopo l'incolla |
| A (Chrome VDI, Edge JPEG) | 2 viste (`s5` Fidi, `s9` Note) | 8/8 etichette fisse su Fidi e 6/6 su Note lette dall'OCR desktop, ma dati alterati (NDG `91000010` → `S1UV0010`, filiale `9102` → `3102`, `59 anni` → `59 enni`) |
| C (AS/400 ACS `24×80` e PCOMM `27×132`) | 2 schermate (`menu_banca`, `lista_subfile`) | griglia allineata (`24×80` entro 2 px; `27×132` NDG σ = 0,43 px, Stato σ = 0,67 px), 0 marcatori PEF; OCRia-nano confonde `O`/`0` sul carattere monospazio |
| D (Excel italiano, scala 100 %) | 1 schermata (30 righe) | 283/286 righe OCR ≥ 0,85 di confidenza; l'intestazione `N. Pratica` attiva il marcatore testuale `n. pratica` (distrattore negativo utile) |

Distanza pHash minima nel pilota: 24 (soglia di scarto ≤ 4).

**Criteri prima di scalare oltre il lotto da 100 immagini:**

1. Verificare con taglio `2K` su Gemini API che le barre di sistema e browser non crescano in proporzione
   (a `1344 × 756` occupavano fino a 190 px su 756) lasciando un viewport PEF realistico per l'incolla 1:1.
2. Misurare il tasso di scarto automatico (magenta, OCR gate, pHash) su 100 immagini con pratiche diverse
   ed eseguire il controllo umano a campione (50 immagini per tipo di `applicativo` per lotto).
3. Verificare nel Batch API a 2K/4K che le risposte inline non superino il limite di 10 MB per riga JSONL
   (altrimenti indirizzare gli output su Cloud Storage).
