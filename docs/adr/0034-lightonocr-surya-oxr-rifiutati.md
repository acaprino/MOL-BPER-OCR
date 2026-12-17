# 0034 — Alternative OCR e modelli visivi valutati

**Stato** · Alternative rifiutate nelle prove indicate  
**Origine** · 22/11/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0036

## Motivazione e scelta

I confronti con LightOnOCR, Surya, OXR e ScreenVLM sono decisioni sperimentali legate al costo, alle risorse e all’accuratezza dei modelli misurati.

## Conseguenze e limiti

Riaprire il confronto solo con versione identificata e corpus comparabile. Un miglioramento sul solo riconoscimento della schermata non prova l’accuratezza sui campi.

<a id="adr-0034"></a>

## Rifiutati LightOnOCR-3, Surya e OXR-1.0 per leggere e dividere le schermate

**Riscontro storico.** Le condizioni della prova si riferiscono alla versione originale.

### Contesto

Il 2026-11-22 si sono guardati quattro modelli aperti come alternativa alla lettura RapidOCR (Stadio A di
`src/training`) o come aiuto di layout sulle schermate:

| Modello | Cosa fa | Licenza dei pesi |
|---|---|---|
| LightOnOCR-3-0.8B | VLM che legge una pagina in markdown, 0,85 miliardi di parametri | Apache-2.0 |
| surya_layout2 | solo layout (riquadri, etichette, ordine di lettura) | AI Pubs Open RAIL-M modificata |
| surya-ocr-2.5 | VLM da 0,69 miliardi per layout, OCR e tabelle; llama.cpp su CPU, GGUF da 629 MB più 207 MB di `mmproj` | stessa licenza di surya_layout2 |
| OXR-1.0-DFINE-layout | solo layout, D-FINE da 19,5 milioni di parametri, GGUF F32 da 78 MB, eseguibile solo con il runtime CrispEmbed | OXR: Apache-2.0 con condizioni aggiuntive |

Nessuno ha un export ONNX; la CPU del PC di sviluppo (Core Ultra 7 155H, 22 thread, 31,5 GB di RAM) non
ha GPU NVIDIA.

### Cosa si è misurato

Solo due modelli sono stati provati; gli altri due sono stati scartati senza prova (surya_layout2 e
surya-ocr-2.5).

- **LightOnOCR-3-0.8B su CPU** (transformers, float32, circa 4,2 GB di RAM), una schermata da 2.054 token
  in ingresso: caricamento con download dei pesi 68 s, poi oltre 9 minuti di generazione senza
  terminare; la prova è stata interrotta. Due kernel (`causal_conv1d`, `flash-linear-attention`) giravano
  nella versione di riserva lenta, quindi il tempo è pessimistico. Il risultato del testo non c'è.
- **OXR-1.0-DFINE-layout su Modal** (CPU 4 thread, CrispEmbed alla revisione
  `893293336fd51c2d4c2086bd93b986c8b8a45624`, build portabile AVX2, pesi con SHA-256 verificato), nove
  schermate da circa 1913x1077:
  - 16-17 s a pagina (codificatore circa 16 s, decodificatore circa 0,6 s), contro 1,4-2,3 s che la
    documentazione di CrispEmbed dichiara per lo stesso modello su 4 thread. La causa dello scarto non
    è verificata.
  - Nessun riquadro `Table` in nessuna delle 18 letture. Di solito un solo `Picture` a tutta pagina; in
    `soggetti-01` e `note-01`, le due viste a occhio, anche il pannello dell'applicazione come `Picture`,
    la riga della data come `Text`, schede del browser e barra delle applicazioni come intestazione e
    piè di pagina. La tabella Elenco Soggetti e il blocco «Nota della richiesta» non sono stati trovati.
  - La seconda lettura di ogni schermata, incollata su una tela 1920x1080, non vale: le schermate erano
    già grandi quanto la tela e sono state tagliate. Vale solo la lettura «com'è».

### Decisione

Nessuno dei quattro entra. Al momento della prova il riferimento era RapidOCR (Stadio A) con LiLT. Il lettore ora distribuito è descritto nell’ADR 0041. Per la dipendenza dall'inquadratura
restano `frame_normalize` (ADR 0001) e le variazioni di inquadratura dell'addestramento (`_reframe()`).

- LightOnOCR: troppo lento su CPU per leggere le schermate qui, senza ONNX né tempi pubblicati.
- OXR: non trova le tabelle sulle schermate dell'applicazione (addestrato su documenti) ed è molto più
  lento di quanto dichiarato.
- Surya: non provato; le soglie della licenza (oltre 5 milioni di dollari di ricavi o di finanziamenti, o
  un prodotto che compete con quelli del licenziante, senza eccezione di ricerca per quest'ultimo caso)
  non sono state valutate per l'organizzazione che usa il progetto.
- OXR ha soglie proprie (uso commerciale libero solo sotto 2 milioni di dollari di ricavi e di
  finanziamenti, citazione obbligatoria in un servizio online): la licenza è stata riconosciuta dallo
  sviluppatore che ha chiesto la prova, per la sola prova, non per un uso.

Non si conclude che questi modelli siano scadenti in generale: non hanno dato un risultato utile qui, a
questo costo.

### Quando riaprire

Con una GPU a disposizione, con un export ONNX ufficiale o tempi su CPU pubblicati, o con la licenza
chiarita. Ogni nuova prova usa pratiche di addestramento o di controllo.

### Come è stata fatta la prova, e una violazione

La prova ha letto una pratica di test, `51027430`, contro la regola allora vigente dell'ADR 0027, modificata il 24 novembre: LightOnOCR su `gestione-fidi-01`, OXR su tutte e nove le
schermate, caricate su Modal, e due immagini di risultato aperte. Nessun parametro di modello è stato
scelto su quella lettura, ma il suo esito ha pesato su questa decisione: chi legge la misura finale su
`51027430` deve saperlo. I file temporanei e la cache dei pesi sono stati cancellati; il caricamento su
Modal non è cancellabile dal progetto.

### Conseguenze e verifica

Nessun comportamento cambia, quindi nessun test. Il progetto non contiene codice di CrispEmbed, né
pesi, né dipendenze nuove.

<a id="adr-0036"></a>

## Rifiutato ScreenVLM per leggere le schermate

**Riscontro storico.** Le condizioni della prova si riferiscono alla versione originale.

### Contesto

Il 2026-11-24 si è provato ScreenVLM (`docling-project/ScreenVLM`, Apache-2.0, 316 milioni di parametri,
Idefics3 con SigLIP2 a 512 px e Granite 165M) come alternativa a RapidOCR (Stadio A di `src/training`) e,
in prospettiva, a LiLT. Legge il testo dai pixel e restituisce ScreenTag: elementi con tipo, riquadro e
testo. La domanda della prova era una sola: quanti valori della verità trascrive identici.

### Cosa si è misurato

Revisione `78df0cc8498bbea1a03eb2816056fc0a76d2f63d` (`main`, checkpoint ScreenParse v2), zero-shot, fotogramma
intero, prompt e parametri della scheda del modello (`max_tokens` 6192, decodifica greedy), su Modal con
vLLM 0.34.0. Schermate: le 149 delle 20 pratiche di addestramento e di controllo; nessuna pratica di test.
Confronto: le letture RapidOCR A1 delle stesse schermate (`outputs/ocr-A1-archivio`, RapidOCR 3.9.2).

Metro: il valore rivisto (`TRASCRITTO`, con chiave canonica, almeno 4 caratteri, spazi normalizzati) compare
identico nel testo letto dalla schermata. Non usa l'allineatore.

| Tipo di valore | RapidOCR A1 | ScreenVLM v2 |
|---|---|---|
| ID (NDG, n. fido, rapporto) | 192/210 (91,4%) | 16/210 (7,6%) |
| Importi | 64/64 (100%) | 0/64 (0%) |
| Date | 99/106 (93,4%) | 23/106 (21,7%) |
| Nomi e ruoli | 241/276 (87,3%) | 11/276 (4,0%) |
| Note e tooltip | 86/115 (74,8%) | 0/115 (0%) |
| Altri | 88/120 (73,3%) | 0/120 (0%) |
| Tutti | 770/891 (86,4%) | 50/891 (5,6%) |

- Con l'allineatore del progetto (`build_dataset`, `exact_text`) RapidOCR A1 dà 1052/1119 (94,0%). Lo stesso
  punteggio per ScreenVLM è stato interrotto prima della fine.
- 51 schermate su 149 non terminano la generazione e arrivano al limite di 6192 token.
- Il testo viene anche inventato: su `51185037/note-01` importi inesistenti ripetuti («Fase 5: 1.000€ -
  1.000€ - 1.000€») al posto della nota; su `51350695/soggetti-01` 5 elementi («Previous Next», «Lista de
  desejos: 0») contro i 103 di RapidOCR.
- Le 9 schermate da 846x677 della pratica `51350695`, dove il pannello riempie il fotogramma, danno 0/64
  contro 56/64 di RapidOCR.
- Tempi: con vLLM 50 schermate in 70-85 s su una L4; con `transformers` circa 25 s a schermata, perché
  `generation_config.json` del modello ha `use_cache: false`. L'attesa di un container GPU è stata di 11-16
  minuti a lancio.

Dal paper (arXiv 2602.14276): ScreenParse è fatto di pagine web renderizzate, le metriche sono tutte di
localizzazione (PageIoU, Recall@50, mAP@50) e la trascrizione del testo non è misurata; su ScreenSpot il
Recall@50 scende da 0,557 (web) a 0,222 (PC).

### Decisione

ScreenVLM non entra. Il confronto fu eseguito contro RapidOCR A1. Il percorso desktop promosso in seguito è documentato nell’ADR 0041.

### Limiti della prova

- **Il controllo positivo non c'è.** Quattro pagine di ScreenParse lette con lo stesso percorso vLLM erano
  state lanciate per verificare il setup e sono state interrotte prima del risultato. Il 5,6% misura questa
  condizione (zero-shot, fotogramma intero, ricetta della scheda con vLLM 0.34.0 e `transformers` 5.24.0,
  mentre il checkpoint è stato scritto con la 4.55.2); non esclude un errore di setup e non è il tetto del
  modello.
- **Non provati:** il ritaglio sul solo pannello dell'applicazione (i ritagli sono pronti, non letti), la
  lettura a riquadri, il checkpoint `v1`, l'addestramento sulle nostre schermate.
- `transformers` e vLLM hanno dato output diversi sulla stessa schermata con decodifica greedy
  (`51185037/soggetti-01`: 843 token con fine-testo contro 6192 al limite).

### Quando riaprire

Con il controllo positivo eseguito e superato, e con la prova sul pannello ritagliato che si stacca da
zero. Ogni nuova prova sceglie sul solo addestramento e controllo del corpus HD (ADR 0044).

### Conseguenze e verifica

Nessun comportamento cambia, quindi nessun test. Il progetto non contiene codice, pesi o dipendenze di
ScreenVLM. Output grezzi, cache convertita e i quattro script della prova sono in
`outputs/screenvlm-bench/`, fuori da git. Le schermate delle 20 pratiche sono state caricate su Modal.
