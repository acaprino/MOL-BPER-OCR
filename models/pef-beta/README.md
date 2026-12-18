# Beta PEF · candidati del 17 e 18 dicembre 2026

Questa prova riguarda la raccolta dei campi PEF sulle tipologie già note. Word, AS/400 e Q-Task compaiono solo come schermate da ignorare. I pesi in questa cartella sono separati dagli asset del client. Restano attivi la [testa distribuita](../../src/edge-agent/assets/templates/bper/screen-head.json) e il [LiLT di base](../lilt/).

**LiLT, 18 dicembre.** Il [candidato P2 per finestre diverse](lilt-layout-v2/README.md) recupera 12 valori sulle pagine PEF native e uno sul gruppo precedente, senza perdite sui tre confronti di validazione. Su Gestione Fidi con i filtri del client mantiene 356 valori corretti su 361. Il test indipendente rimane riservato.

**Finestre piccole.** Il [nuovo esperimento](compact/README.md) usa 2.301 immagini per addestrare la sola testa sulle patch, 832 per scegliere i pesi e la soglia e 100 monitor indipendenti per la verifica. La sezione storica qui sotto descrive il corpus prima delle 420 aggiunte. Per riprodurla usare il codice e i dati di `d6da08f`.

**Aggiornamento dopo la correzione del localizzatore e del decoder.** La [verifica per fotogramma](../../docs/adr/0078-verifica-cattura-pef.md) documenta i nuovi criteri e i comandi. I [risultati della cattura](capture-check.json) e la [verifica dei campi](field-check.json) riguardano il codice aggiornato, a pesi invariati. Resta attiva la testa distribuita. Le prove sotto questa sezione descrivono il punto di partenza.

**Confronto storico prima delle correzioni.** Sulle nuove scene con finestra massimizzata la nuova testa ammette 33 pagine utili su 39 contro 38 della distribuita. Sulle otto pratiche di verifica LiLT resta a 450 valori corretti su 485. Prima di una promozione occorre risolvere le perdite di Gestione fidi e verificare la scelta della tabella nell’Elenco.

## Come leggere la prova

La revisione di partenza è [59a7ff8](https://github.com/acaprino/MOL-BPER-OCR/commit/59a7ff87cb81301831aa6614e78c61724d8ce318). Le immagini sono sintetiche. Le prove misurano il riconoscimento su un monitor statico e la lettura su una pagina nativa. Una stessa pratica può fornire più osservazioni correlate. I risultati non stimano la percentuale di pratiche complete sul posto di lavoro.

| Domanda | Dati | Unità |
|---|---|---|
| Dove sta la pagina e quale famiglia mostra? | [Desktop multiapp](../../data/desktop-multiapp/README.md) | Monitor intero |
| Cosa passa dopo il controllo dei bordi e della scheda attiva? | [111 monitor nuovi](../../data/pef-beta/desktop/manifest.jsonl) | Fotogramma singolo |
| Quali campi ricostruisce LiLT a parità di OCR? | [Pagine native](../../data/pef-beta/lilt/) | Valore visibile nella singola pagina |

## DINOv3

Il backbone ViT-S/16 è congelato. La nuova [testa sulle patch](screen-head-patch.json) ha uno strato nascosto di 512 unità e 12 epoche di addestramento. La [testa lineare](screen-head-lineare.json) serve al confronto e non fornisce un riquadro. Il trainer ha selezionato la testa sulle patch con quota minima 0,4533854. I pesi e la soglia sono rimasti fissi durante la verifica separata.

Il trainer legge solo [examples.jsonl](../../data/desktop-multiapp/examples.jsonl). Le 320 aggiunte portano il fit da 1.621 a 1.941 immagini. La validazione rimane di 772 immagini. Per le righe già disponibili sono stati riusati i token, verificando la versione degli esempi, l’ordine, le griglie e le etichette delle patch. Il controllo storico di 772 immagini e il lotto di robustezza sono rimasti fuori da questa corsa.

Per rigenerare da zero, dalla radice del repository con il backbone locale e due cartelle di destinazione nuove, si usano i comandi seguenti.

```sh
python -m tools.train_screen_head embed --corpus data/desktop-multiapp --extraneous data/desktop-multiapp --out outputs/pef-tokens
python -m tools.train_screen_head fit --corpus data/desktop-multiapp --embeddings outputs/pef-tokens --out outputs/pef-heads
```

[Misure e impronte](screen-metrics.json) distinguono `installed` (testa nel client), `previous` ([candidata precedente](../desktop-multiapp/screen-head-patch.json)) e `candidate` (nuova testa). Il voto dei vicini distribuito è riportato a parte in `trainer.nearest_shipped_examples`. Le famiglie sono Elenco pratiche, Soggetti, Gestione fidi e Note. Il riconoscimento della famiglia lascia al testo la distinzione tra gli step interni.

La lettura grezza è indicata da `raw_`. La seconda misura usa `frame_window_in_work_area`, la decisione di `BPERCaptureWorker._record_decision` e il rifiuto delle finestre parziali. Il riquadro deriva dai pixel del monitor. La prova non simula attesa, continuità fra fotogrammi, cambio di pratica, accodamento o scrittura dei dati.

### Confronto della decisione sul singolo fotogramma

La validazione contiene 250 pagine da acquisire, 132 viste PEF da ignorare e 390 schermate estranee. La verifica separata comprende 63 pagine da acquisire, 24 viste PEF da ignorare e 24 schermate di altri programmi. Dai 113 rendering sono state tolte due seconde copie di pagine dell’Elenco. Nessuna delle 111 immagini ha la stessa impronta delle immagini di addestramento o validazione.

| Insieme | Testa | Pagina corretta | Famiglia errata | Mancate | PEF da ignorare ammesse | Estranee ammesse |
|---|---|---:|---:|---:|---:|---:|
| Validazione | Distribuita | 234/250 | 1 | 15 | 49/132 | 2/390 |
| Validazione | Precedente | 238/250 | 1 | 11 | 12/132 | 0/390 |
| Validazione | Nuova | 238/250 | 0 | 12 | 13/132 | 0/390 |
| Verifica | Distribuita | 54/63 | 0 | 9 | 0/24 | 0/24 |
| Verifica | Precedente | 52/63 | 2 | 9 | 0/24 | 0/24 |
| Verifica | Nuova | 54/63 | 0 | 9 | 0/24 | 0/24 |

In validazione la nuova testa da sola riconosce 247/250 pagine e indica uno scatto su 18/132 viste PEF da scartare. Dopo i controlli restano 13 ammissioni improprie, distribuite fra causale, delibere, elenco vuoto, menu, avviso e visualizzatore. Nella verifica separata la testa individua le 63 famiglie corrette. La verifica della scheda attiva ferma tutte e sei le confusioni di Istruttoria con Fidi o Note.

| Verifica separata sulle pagine utili | Distribuita | Nuova |
|---|---:|---:|
| Riferimento 1912 × 1012, incluso nelle massimizzate | 10/10 | 10/10 |
| Massimizzata | 38/39 | 33/39 |
| Libera | 16/16 | 16/16 |
| Pannello laterale | 0/8 | 5/8 |

**La nuova testa perde cinque pagine massimizzate rispetto alla distribuita.** Il miglioramento con il pannello laterale compensa il calo nel totale. Le sei perdite sulle massimizzate riguardano le viste 5, 6 e 8 di Gestione fidi. A [1440 × 1120](../../data/pef-beta/desktop/holdout-probe-08-p5.png) il riquadro proposto e la finestra non concordano. A [1536 × 1040](../../data/pef-beta/desktop/holdout-probe-12-p5.png) la finestra viene giudicata parziale. Le altre tre perdite riguardano l’[Elenco con pannello](../../data/pef-beta/desktop/holdout-probe-13-p1.png). Ogni formato è legato a una pratica, quindi il campione non isola l’effetto della sola larghezza.

## LiLT

Il checkpoint iniziale è [LiLT del client](../lilt/model.safetensors). L’adattamento riguarda il classificatore dei ruoli e cinque matrici dell’ultimo blocco di attenzione. L’ordine dei 37 ruoli rimane quello di [labelmap.json](../lilt/labelmap.json). La supervisione riguarda le 32 chiavi PEF del flusso. Il rilevatore PP-OCRv6 e il riconoscitore OCRia-nano restano invariati.

### Provenienza e separazione

Le pagine sono renderizzate in Chromium a zoom 100%, con il sito isolato da [capture_assets](../../bper-emulator/desktop/capture.py). La base grafica è `872da74` con `capture.patch`. Tutti i PNG sono nativi, senza ritagli da video o ricampionamenti. Le identità di addestramento sono quelle di `beta_cases()`, da `schermo-145` a `schermo-170`. Quelle di validazione e verifica sono nuove. Si controllano pratica, numero, nominativi, NDG, numero di rapporto e SHA-256 tra partizioni. Il garante istituzionale sintetico `99800000` può ripetersi.

Nel [manifest di ciascuna partizione](../../data/pef-beta/lilt/train/manifest.jsonl) sono riportati lo stato, la fase, il tipo, la vista e i riquadri del DOM. `also` identifica una seconda sosta con immagine e campi identici. Le righe di `samples.jsonl.gz` seguono l’ordine del manifest e contengono le parole, i riquadri OCR, i ruoli e i valori attesi. Al modello arrivano solo le parole e la loro geometria.

Sono escluse le viste di Istruttoria e le copie esatte. Per le righe soggetto si usano i tre ruoli condivisi. Dei fidi si valuta la prima riga. Per la nota si usa il testo intero espanso. I segmenti multiriga si ricompongono in ordine. Un’associazione parola-campo richiede centro del riquadro nella cella con tolleranza di 2 px e testo concorde dopo normalizzazione Unicode NFKC, confronto senza distinzione di maiuscole e rimozione degli spazi. I disallineamenti sono esclusi dalla funzione di perdita con `IGNORE`. Il valore completo rimane nella misura anche se l’OCR l’ha letto male.

### Metodo di addestramento e lettura dei risultati

[Configurazione ed epoche](lilt-validation.json) riportano le impronte, i parametri e le misure di selezione. Con il seme 7 si usano gruppi di quattro pagine per quattro epoche. Si memorizzano gli ingressi dell’ultimo blocco congelando i primi undici. Si usa il primo token di ciascuna parola nei segmenti da massimo 512 token di `training.model.encode_chunks`. L’adattamento LoRA ha rango 8, scala 2 e matrici iniziali A con inizializzazione Kaiming uniforme e B a zero. La classe di sfondo pesa 0,25. La selezione massimizza il numero di valori corretti su validazione. A parità prevalgono meno chiavi extra, poi la F1 sui ruoli e infine l’epoca precedente.

Il [confronto separato](lilt-holdout.json) usa gli stessi risultati OCR per entrambi i modelli. `correct` conta i valori interi corretti con la normalizzazione di `classify_value`. `extra_keys` indica le chiavi PEF restituite oltre quelle annotate nella vista. Alcune possono derivare dalle regole di coerenza, quindi non sono necessariamente valori inventati. Una pagina è esatta solo se tutti i valori attesi coincidono e non ci sono chiavi extra. Le misure `filtered` aggiungono il riconoscimento del perimetro PEF, il controllo dei tooltip, la lettura delle righe della nota visibile e la coerenza dei campi di `build_extraction_result`. Mancano la normalizzazione di uno scatto di desktop, la fusione fra schermate e la verifica dell’esportazione.

### Confronto dei valori

Delle 331 pagine native generate, dieci erano fuori catalogo e otto duplicavano una pagina della stessa pratica. Restano 313 immagini diverse. Tutte e tre le partizioni coprono le 32 chiavi. Le 203 pagine di addestramento contengono 45.634 parole OCR. Dei 1.854 segmenti di campo, 22 non si allineano con sicurezza. Sono state escluse dalla supervisione 144 parole.

| Partizione | Pratiche | Pagine | Valori attesi | Base corretti | Candidato corretti | Chiavi oltre il perimetro, base → candidato |
|---|---:|---:|---:|---:|---:|---:|
| [Addestramento](../../data/pef-beta/lilt/train/) | 26 | 203 | 1.598 | — | — | — |
| [Validazione](../../data/pef-beta/lilt/val/) | 6 | 48 | 380 | 365 | 365 | 32 → 0 |
| [Verifica separata](../../data/pef-beta/lilt/test/) | 8 | 62 | 485 | 450 | 450 | 42 → 0 |

Il candidato della prima epoca ha vinto a parità di punteggio sulle quattro epoche. Nella verifica separata entrambi i modelli mancano 21 valori e ne sbagliano 14 dopo la decodifica. Con le regole del lettore i totali passano a 23 mancanti e 12 sbagliati. In entrambi i casi sono corretti 450 valori su 485 (92,8%).

**I campi extra sono descrizioni vere del prodotto.** Il protocollo conta `tipo` come codice della pratica solo nell’Elenco. Il dettaglio mostra invece un testo come «BPI Mutui». Il LiLT di base riproduce quel testo in tutte le 32 occorrenze di validazione e in tutte le 42 di verifica. Il candidato le omette. È questo il motivo per cui le pagine esatte secondo la definizione ristretta salgono da 12 a 45 su 62. Nessun campo richiesto in più risulta corretto. La descrizione e il codice vanno distinti quando si valuta un futuro candidato.

| Dimensione della pagina | Valori corretti su attesi, entrambi | Dopo i controlli, entrambi |
|---|---:|---:|
| 1912 × 1012 | 84/86 | 84/86 |
| 1280 × 1025 | 51/57 | 51/57 |
| 1920 × 1053 | 66/66 | 66/66 |
| 1912 × 1030 | 57/63 | 57/63 |
| 2160 × 1200 | 50/50 | 49/50 |
| 1536 × 940 | 56/58 | 56/58 |
| 2560 × 1440 | 54/61 | 55/61 |
| 2880 × 1620 | 32/44 | 32/44 |

A 2880 × 1620 il lettore sbaglia l’NDG in quattro viste della stessa pratica. Vanno controllati i [Soggetti](../../data/pef-beta/lilt/test/test-probe-14-p4.png) e i [Fidi](../../data/pef-beta/lilt/test/test-probe-14-p5.png) prima di considerare la lettura affidabile su finestre molto larghe.

### Un limite della scelta della tabella

Nell’[Elenco con due tabelle](../../data/pef-beta/lilt/test/test-probe-08-p1.png) la prima intestazione è centrata a 336 px, la seconda a 754 px e la riga utile a 802 px. La funzione `_list_columns` di [evaluation.py](../../src/training/evaluation.py) usa la prima intestazione riconosciuta. Può quindi scartare valori della seconda tabella anche con ruoli corretti.

Nella [diagnosi separata](lilt-diagnostic.json), quando c’è una sola parola classificata come NDG e più intestazioni ABI sopra la riga, si mantiene solo l’ancora ABI più vicina per la decodifica. Si mantengono le parole classificate e i loro ruoli. Entrambi i modelli recuperano 10 valori sulle tre viste di validazione coinvolte. Nella verifica recuperano 15 valori su cinque viste, ma lo stato mancante in [test-probe-10-p2](../../data/pef-beta/lilt/test/test-probe-10-p2.png) diventa errato. La prova non cambia i risultati ufficiali né il client. Prima di introdurre una correzione servono riscontri sull’allineamento della colonna e sulla visibilità della cella, anche con scorrimento orizzontale. Per una nuova decisione indipendente occorreranno altre pratiche.

## Caricare il candidato LiLT in memoria

Il file [lilt-adapter.safetensors](lilt-adapter.safetensors) contiene le matrici LoRA e il classificatore completo, per un totale di 71.461 parametri addestrati. Servono il modello base con Git LFS e l’ambiente Python di addestramento. Il frammento seguente, eseguito dalla radice del progetto, lascia invariati i file del client.

```python
import hashlib
import json
from pathlib import Path
import torch
from safetensors.torch import load_file
from transformers import AutoTokenizer, LiltForTokenClassification

base = Path("models/lilt")
folder = Path("models/pef-beta")
run = json.loads((folder / "lilt-validation.json").read_text(encoding="utf-8"))
adapter = folder / "lilt-adapter.safetensors"

def verify(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Impronta inattesa per {path}")

for filename, expected in run["base"].items():
    verify(base / filename, expected)
verify(adapter, run["adapter_sha256"])
torch.set_num_threads(1)
tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True, use_fast=True)
model = LiltForTokenClassification.from_pretrained(base, local_files_only=True).eval()
update = load_file(adapter)
attention = model.lilt.encoder.layer[11].attention.self
with torch.no_grad():
    for name in ("query", "key", "value", "layout_query", "layout_key"):
        change = update[name + ".B"] @ update[name + ".A"]
        getattr(attention, name).weight.add_(2.0 * change)
    model.classifier.weight.copy_(update["classifier.weight"])
    model.classifier.bias.copy_(update["classifier.bias"])
```

Per verificare le predizioni si usano `training.model.predict` con i ruoli del modello di base e `training.evaluation.decode_fields`. Le impronte per immagine si ottengono con SHA-256 della lista dei ruoli serializzata da `json.dumps(predicted_roles).encode()`. La verifica della corsa ha ricaricato il checkpoint ricomposto, riprodotto i risultati di validazione e confrontato anche cinque passaggi completi di inferenza senza cache, compresi Elenco con e senza tooltip, sul formato 1912 × 1012.
