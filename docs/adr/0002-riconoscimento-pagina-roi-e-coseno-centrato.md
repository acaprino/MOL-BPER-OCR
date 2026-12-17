# 0002 — DINOv2 e prototipi storici

**Stato** · Superata per il desktop. Conservata come riferimento sperimentale  
**Origine** · 17/08/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0003, 0030, 0031, 0038

## Motivazione e scelta

Le vecchie prove confrontavano la regione utile con prototipi distribuiti e vincolati alla geometria. La verifica della geometria evitava di confrontare rappresentazioni incompatibili. Il desktop attuale usa DINOv3 e la testa della 0071.

## Conseguenze e limiti

Leggere le misure riportate qui come baseline storiche. Il pacchetto attuale segue la 0041. Le evidenze tabellari spiegano una delle confusioni tra Fidi e Note.

<a id="adr-0002"></a>

## Confrontare le pagine DINOv2 sul contenuto della finestra

**Riscontro storico.** Le condizioni della prova si riferiscono alla versione originale.

Il classificatore DINOv2 confronta la finestra normalizzata con i prototipi distribuiti. Prende tutta la larghezza fra il 20% e il 98% dell’altezza e la ridimensiona a 224 × 224. Sottrae il centroide dei prototipi sia alla query sia ai vettori di riferimento prima di calcolare il coseno. Con un solo prototipo usa il coseno grezzo. La soglia base è 0,35. [Classificatore](../../src/edge-agent/page_classifier.py)

### Perché servono entrambe le trasformazioni

La vecchia ROI intercettava le schede del browser. Su una striscia di 847 × 122 pixel il successivo ritaglio centrale conservava appena il 14,4% della larghezza. Cambiare geometria recuperava le pagine, ma lasciava quasi indistinguibili i punteggi. Sulle stesse nove finestre di riferimento:

| Trasformazione | Pagine corrette | Margine medio tra le prime due |
|---|---:|---:|
| Striscia superiore e ritaglio centrale | 5/9 | 0,0023 |
| Contenuto intero ridimensionato | 9/9 | 0,0036 |
| Contenuto intero e coseno centrato | 9/9 | 0,1165 |

La soglia iniziale separava i riferimenti corretti (minimo 0,664 sulle tre scale provate) da due soli sfondi sintetici (0,096 e 0,200). Il rifiuto delle finestre estranee in esercizio richiede anche il confronto con le classi di scarto e il controllo OCR. [Ammissione della cattura](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md)

### Quali esempi rappresentano una pagina

Nelle prove di agosto, mescolare ritagli da registrazione e riferimenti nelle classi pagina fece scendere il riconoscimento sui riferimenti da 9/9 a 1/9. Tenere separati i negativi in tre classi di scarto conservò il 9/9. Con prototipi costruiti solo da scatti diretti, il risultato fu 10/15 su altri scatti diretti. Anche aprire o comprimere la nota poteva cambiare la classe proposta.

Il test di regressione colloca le nove finestre di riferimento su un monitor sintetico. La prova HD separata ha misurato il DINOv2 distribuito su 134 viste dell’emulatore: 41 corrette, nessuna delle 44 con tooltip. I due risultati riguardano popolazioni diverse. [Test di inquadratura](../../tests/test_page_classifier.py) · [Confronto HD e protocollo per i nuovi modelli](0044-corpus-emulatore-hd.md)

<a id="adr-0003"></a>

## Verificare la geometria dei prototipi all’avvio

La chiave dei prototipi comprende la geometria. Scartare la cache quando cambiano modello o dimensioni evita una corrispondenza plausibile fra vettori incompatibili.

<a id="adr-0030"></a>

## I prototipi delle pagine sono distribuiti con l'app, non calcolati all'avvio

I prototipi erano preparati prima della distribuzione. Il desktop non doveva ricostruirli da immagini del cliente all’avvio.

<a id="adr-0031"></a>

## Il pacchetto contiene il modello DINOv2

Includere il backbone nel pacchetto eliminava il download al primo avvio. Il vincolo offline sopravvive al passaggio da DINOv2 a DINOv3.

<a id="adr-0038"></a>

## Rifiutare una falsa pagina Note quando sono visibili intestazioni tabellari

**Riscontro storico.** Le condizioni della prova si riferiscono alla versione originale.

### Decisione e misure storiche

DINOv2 confondeva pagine finanziarie a finestra larga con le Note anche dopo la normale
inquadratura e il preprocessing del worker. Nei fotogrammi di riferimento la barra del menu
PEF copre circa l'85% della larghezza. In una cattura diretta a 1915 px ne copre il 47%.
Un secondo ritaglio ricostruito da questa barra ha migliorato alcune famiglie ma ha anche
assegnato tooltip al Fido senza popup. Il solo margine di 0,10 avrebbe rifiutato una vera
Nota compressa (`tests/fixtures/frames/no-tooltip/base-9a-chiuso.png`).

La pagina Note usa quindi `ml_excludes_table_sections` nel catalogo distribuito. Solo
quando il prototipo propone quella pagina sopra la soglia di similarità, il classificatore
verifica la disposizione delle barre. Il menu PEF e la scheda identificativa producono
due barre scure allineate a destra. Le tabelle di Soggetti e di Fidi aggiungono proprie
intestazioni scure; il pannello Nota della richiesta ha un'intestazione grigia. Tre barre
scure larghe, distinte e allineate sono un riscontro contrario alle Note. In questo caso
il classificatore si astiene e la vista resta da identificare.
Il numero di barre da solo non identifica la variante della pagina finanziaria.

Nella misura sulle schermate di dettaglio dell'archivio, escluse la pratica di riferimento
dei prototipi e tutte le pratiche di test, le barre aggiuntive erano visibili su 64/64
Soggetti e Fidi di addestramento e su 7/7 di controllo. Erano assenti su tutte le 17 Note
di addestramento e su entrambe le Note di controllo. I cinque fogli Scheda Privati di
addestramento erano privi della struttura; il controllo da solo non riconosce questi
negativi. Barre parzialmente tagliate dallo scorrimento o un nuovo tema BPER possono far
perdere questo riscontro. Una nuova disposizione delle vere Note richiede di verificarlo
nuovamente. `tests/test_page_classifier.py` esercita sia una falsa Nota reale sia la Nota
compressa con DINOv2.

| Campione di dettaglio | False Note prima → dopo | Vere Note riconosciute prima → dopo |
|---|---:|---:|
| Addestramento, 86 schermate | 39 → 0 su 69 | 16 → 16 su 17 |
| Controllo, 9 schermate | 7 → 0 su 7 | 2 → 2 su 2 |

I rifiuti evitano l'acquisizione con l'etichetta sbagliata. Il titolo della pagina visitata
richiede una lettura ulteriore o uno scatto manuale.
