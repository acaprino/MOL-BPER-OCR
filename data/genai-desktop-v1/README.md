# Desktop sintetici v1 · Lotto 01

Usa queste **100 schermate** alla fine del ciclo di training DINOv3 per verificare
se il riconoscimento resiste al cambio di contenitore e se un'altra applicazione
viene scambiata per PEF. La prima versione è del 16 dicembre 2026.

[Immagini](immagini/) · [Manifest](manifest.jsonl) · [Indice visivo da aprire in locale](indice.html) · [Rapporto di generazione](rapporto.md) · [Indice dei dati](../README.md)

## Quali esempi contiene

| Modalità | PNG | Che cosa si misura |
|---|---:|---|
| B | 40 | Pagina PEF catturata dall'emulatore e incollata 1:1 in una cornice generata. Confronta la pagina riconosciuta fra browser, Citrix, RDP e app web installate |
| A | 6 | PEF ridisegnata. Misura applicativo e pagina separatamente dalla modalità B, perché il generatore altera i testi |
| C | 24 | Terminali 5250 sintetici. Verifica quanti vengono scambiati per PEF. L'applicativo AS/400 reale del processo resta da identificare |
| D | 30 | Word, Excel, Outlook, PDF, Esplora file, siti esterni e desktop vuoti. Misura i falsi positivi anche quando compaiono termini bancari |

## Come eseguire la verifica

1. Fissa testa, soglie ed esempi di riferimento prima di aprire il lotto. Usa il
   [prompt DINOv3](../../docs/avvio-dinov3-desktop.md) per l'esperimento completo.
2. Leggi `manifest.jsonl` da `data/genai-desktop-v1/` oppure da
   `/recvol/genai-desktop-v1/` sul volume Modal `ocria-nano-train`. Risolvi ogni
   `file` rispetto alla cartella del manifest. Verifica 100 percorsi univoci e le
   impronte prima dell'inferenza. I file da `001.png` a `100.png` sono tutti accettati.
3. Passa il desktop intero al percorso in esame. Usa le etichette del manifest.
   `viewport_box` serve al controllo dell'incolla, mai per indicare al router dove
   cercare. Per BPER PEF usa la coppia `applicativo` e `pagina`. Anche un foglio
   Excel può avere `pagina=elenco_pratiche`.
4. Riporta le pagine corrette su 40 B e 6 A, i falsi positivi PEF su 24 C e 30 D
   e gli errori per contenitore. Per questo confronto il catalogo PEF considera
   C e D esterni al processo. Un rifiuto corretto di C non dimostra il riconoscimento
   del vero AS/400.

Le 46 pratiche sintetiche PEF sono già nel gruppo di addestramento nativo.
Il risultato misura la robustezza su **pratiche note**. Non sommarlo al test cieco.
Escludi queste schermate dal fit, dalla taratura e dalla banca degli esempi.
Non usarle per apprendere o verificare valori OCR, LiLT, vista o fase.

## Come leggere una riga del manifest

| Campi | Significato |
|---|---|
| `file`, `sha256`, `dimensione` | Percorso relativo, SHA-256 sui byte del PNG, larghezza e altezza in pixel |
| `provenienza`, `uso`, `modalita` | Origine `genai`, uso `test_robustezza` e modalità A–D |
| `applicativo`, `pagina`, `vista`, `fase` | Etichette decise prima della generazione. L'eventuale fase B deriva dal navigatore dell'emulatore |
| `pratica_emulatore`, `ruolo_emulatore`, `ruolo_pratica` | Chiave sintetica, ruolo `sintetica` nel simulatore e ruolo `addestramento` della sorgente nel CSV di `emulator-shapes-train-v1`. Nulli in C e D |
| `container`, `window_state`, `aspect_ratio`, `ui_scale` | Contenitore, stato finestra, rapporto e scala richiesti. `container_verificato` registra il controllo visivo |
| `viewport_box`, `testo_affidabile` | In B, rettangolo a ±10 con estremi destro e inferiore esclusi. Il flag indica che il testo incollato è rimasto intatto |
| `strumento`, `modello`, `seed`, `prompt`, `prompt_sha256` | Strumento e ID disponibile, variante, prompt archiviato e SHA-256 sui suoi byte UTF-8. L'ID resta nullo per 29 generazioni native dell'harness |

Le cartelle locali di lavorazione, i 45 scarti, le cornici e le catture intermedie
restano in `outputs/nano-banana-lotto-01/`. Per le eccezioni specifiche di questa
versione vedi [ADR 0069](../../docs/adr/0069-test-robustezza-desktop.md).
