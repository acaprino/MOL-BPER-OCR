# Indice e architettura dei dati (`data/`)

Per seguire una pratica apri la [guida operativa](../docs/processo-operativo-data-entry.md) e il [registro locale](processo-mutui/registro.html). Le schede **Passi**, **Archi** e **Campi** collegano le azioni dell’operatore alle fonti. Per distinguere stati PEF e Q-Task, selezioni ed esiti confronta le [22 riletture](recordings-index/riletture.csv) con il [player](recordings-index/indice.html).

Per la testa DINOv3 usa [desktop-multiapp](desktop-multiapp/README.md). L’[atlante](desktop-multiapp/indice.html) mostra tutte le 4.485 schermate. La sezione [Copertura e audit](desktop-multiapp/README.md#copertura-e-audit) descrive quali entrano nel trainer e perché.
Per la [beta PEF](../models/pef-beta/README.md) consulta le [pagine native a dimensioni e zoom diversi](pef-beta/lilt-layout-v2/README.md), il [corpus LiLT precedente](pef-beta/lilt/) e i [monitor della verifica separata](pef-beta/desktop/).
Per il processo mutui completo (12 video, 23 pratiche con Q-Task + 1 solo PEF, 16 applicativi, 269 chiavi e 295 descrizioni di trasferimenti, 74 regole) leggi [`docs/processo-mutui.md`](../docs/processo-mutui.md).

---

## Mappa delle raccolte in `data/` per dominio di governance

Le cartelle di `data/` sono separate in **tre domini non mescolabili** ([ADR 0027](../docs/adr/0027-ogni-pratica-ha-un-ruolo.md), [ADR 0044](../docs/adr/0044-corpus-emulatore-hd.md), [ADR 0077](../docs/adr/0077-desktop-multiapp.md), [ADR 0073](../docs/adr/0073-grafo-mutui-e-desktop.md)):

### 1. Fonti reali riservate (contengono PII bancaria — **vietato** inviarle all'esterno o usarle nei pesi)

| Cartella | Peso / File | Contenuto | Ruolo nel progetto | Vincoli rigidi |
|---|---:|---|---|---|
| [`recordings/`](recordings/) | `1.881,1 MB` · 12 `.mp4` *(Git LFS)* | 12 registrazioni integrali delle sessioni BPER / MOL (`V01`–`V12`, `07:27:59,595`, `1920 × 1080` / `1910 × 1076`) | Fonte primaria per ricostruzione processo, regole operative, zoom/layout e fedeltà di `bper-emulator` | Nessun fotogramma reale entra nei dataset o nei modelli |
| [`dataset/`](#archivio-storico-delle-pratiche-in-datadataset) | `55,2 MB` · 240 `.png` + 3 `.csv` | Archivio storico CLI/VLM: 240 schermate reali di 33 pratiche (`18` addestramento, `2` controllo, `13` test) e verità `valori.csv` (`2.051` valori) | Benchmark CLI (`main.py`), storia misure OCR/LiLT e confronto locale con il simulatore | Vietato caricarlo su servizi esterni o su Modal ([avvio DINOv3](../docs/avvio-dinov3-desktop.md)); pratiche `test` sigillate |
| [`fonti/`](fonti/2026-11-27-referente/README.md) | `4,8 MB` · 31 `.png` + testo + `sha256.csv` | Risposta della referente del data entry del 27/11/2026 con 31 schermate incollate non modificate | Documentazione di menu, filtri, icone e tooltip nella [guida PEF](../docs/guida-pef.md) | Uso documentale locale; escluso da `valori.csv`, dataset e prompt |

### 2. Processo mutui e indice unificato delle registrazioni (Zero-PII)

| Cartella | Peso / File | Contenuto | Ruolo nel progetto | Origine vs file derivati |
|---|---:|---|---|---|
| [`recordings-index/`](recordings-index/README.md) | 38 file | Indice unificato (16 fps + audio + 1080p) di `V01`–`V12`: [`catalogo-unificato.json`](recordings-index/catalogo-unificato.json), [`intervalli.csv`](recordings-index/intervalli.csv) (`4.478` righe a 19 colonne: confini 16 fps + verifica multimodale), `video.csv`, `pratiche.csv` (`C01`–`C23`), `stati_pef.csv`, `riletture.csv`, `riscontri.csv`, `campi.csv`, `riferimenti_campi.csv`, `passaggi.csv`, `marcatori_ocr.csv`, `fotogrammi/V01..V12.csv.gz`, `schede/V01..V12.md` e player `indice.html` | Tempi, pratiche, campi e interpretazioni degli intervalli | Tabelle e catalogo di origine. Il player viene generato da `tools/index_mutui.py` |
| [`processo-mutui/`](processo-mutui/README.md) | 12 file | [Grafo](processo-mutui/grafo.json) operativo a 104 nodi e 857 archi. Il [catalogo](../bper-emulator/README.md#catalogo-dei-366-esercizi) ha 366 esercizi. Il simulatore aggiunge 4 varianti separate e un catalogo indipendente di 288 esercizi PEF. | [Registro](processo-mutui/registro.html) per l’operatore e [atlante](processo-mutui/indice.html) di 4.165 immagini con 81 nodi, 233 archi e le prime 48 chiavi di pratica | `python -m tools.index_mutui` legge il grafo e il catalogo. Rigenera gli indici, la cronologia, il registro e i riscontri dei campi. |

### 3. Desktop sintetici per DINOv3

[`desktop-multiapp/`](desktop-multiapp/README.md) raccoglie 4.485 PNG in `immagini/`. Da [manifest.jsonl](desktop-multiapp/manifest.jsonl) si ricavano 3.485 [esempi](desktop-multiapp/examples.jsonl) su 122 pratiche, 1.941 per il fit, 772 per la validazione e 772 per il test. Le 600 schermate di consultazione, le 200 di controllo congelato e le 200 di robustezza sono escluse dagli esempi. La [decisione 0077](../docs/adr/0077-desktop-multiapp.md) definisce l’assegnazione e i controlli.

### Pagine e monitor della beta PEF

La raccolta sintetica [`pef-beta/`](pef-beta/) resta separata dall’atlante.

- [`lilt-layout-v2/`](pef-beta/lilt-layout-v2/README.md) comprende 2.803 PNG nativi distinti di 40 pratiche. Il [candidato P2](../models/pef-beta/lilt-layout-v2/README.md) usa i 1.211 PNG ammessi di 24 pratiche di addestramento. Otto pratiche servono alla validazione e otto al test indipendente, ancora riservato. I [cinque casi aggiuntivi con due linee](pef-beta/lilt-layout-v2/robustness/manifest.jsonl) sono esclusi da addestramento e selezione.
- In [`lilt/`](pef-beta/lilt/) ciascuna partizione del corpus precedente ha PNG nativi, un manifest dei campi visibili e le parole OCR allineate in `samples.jsonl.gz`. P2 riutilizza otto schermate p7 di `lilt/train/` per mantenere la dicitura lunga della garanzia. Le 48 pagine di `lilt/val/` servono al confronto.
- Le otto pratiche di `lilt/test/` e [`desktop/`](pef-beta/desktop/) sono le stesse, viste rispettivamente nella pagina e sul monitor intero. I 111 monitor sono riservati alla misura dei candidati fissati. Escluderli da addestramento, scelta delle soglie e riferimenti.

### Flusso di dipendenza e rigenerazione

```mermaid
flowchart LR
    REC["recordings/*.mp4"] -.->|"riferimenti temporali"| RIDX["recordings-index/"]
    GRAF["processo-mutui/grafo.json"] --> IDX["tools.index_mutui"]
    RIDX --> IDX
    GRAF --> CAP["bper-emulator/desktop/capture.py"]
    CAP --> PUB["tools.desktop_multiapp"]
    PNG["desktop-multiapp/immagini/"] --> PUB
    PUB --> M["desktop-multiapp/manifest.jsonl"]
    M --> IDX
    M --> EX["desktop-multiapp/examples.jsonl"]
    M --> GAL["desktop-multiapp/indice.html"]
    IDX --> OUT["processo-mutui/indice.html e CSV"]
```

---

## Corpus nativi su Modal

Il volume `ocria-nano-train` è montato in `/recvol` nei lavori di training.
I PNG nativi sono catture dell'emulatore alla dimensione richiesta. La cartella locale
`outputs/` contiene risultati di esecuzione e copie di lavoro, escluse da Git.

| Radice nel volume | Contenuto e impiego |
|---|---|
| `emulator-hd-v1/` | 2.050 schermate a dimensioni fisse. Riferimento HD per il router e per i dataset di lettura OCR e LiLT |
| `emulator-shapes-train-v1/` | Pagine native a dimensioni diverse. Addestramento della testa del router per pratica |
| `emulator-shapes-v2/` | Pannelli distinti di controllo e test. Per confrontare i candidati si apre solo il controllo, partendo da 1912 × 1012 |
| `labels-7-8-v1/` | Etichette corrette delle viste di Gestione Fidi per i corpus precedenti alla correzione dei tooltip |
| `genai-desktop-v1/` | Replica remota delle prime 100 schermate di robustezza di [`data/desktop-multiapp/`](desktop-multiapp/README.md) |

Le radici `emulator-*` restano invariate. Per le misure su finestre casuali e i lotti
sigillati consulta la [guida al training](../src/training/README.md).

---

## Archivio storico delle pratiche in `data/dataset/`

Per individuare una schermata, parti da `pratiche.csv` e verifica il ruolo della pratica.
Cerca poi il file in `schermate.csv`. La chiave `Schermata` collega le righe di `valori.csv`.

```
data/dataset/
  pratiche/<id>/<pagina>-<NN>.png     240 schermate di 33 pratiche
  pratiche.csv                        una riga per pratica: Pratica;Ruolo;Schermate;Valori
  schermate.csv                       una riga per schermata
  valori.csv                          la verità: una riga per valore
```

Le misure storiche dei due percorsi OCR + LiLT sono documentate separatamente in [Confronto dei modelli](../docs/ocr-lilt.md).

### Nomi

- **Pratica:** il numero di pratica (`51350695`), come sta sull'intestazione della scheda Soggetti.
- **Schermata:** `<pagina>-<NN>`, con `NN` a due cifre e la schermata base della pagina per prima. Pagine: `elenco`, `soggetti`, `gestione-fidi`, `note`, `scheda-privati`. L'id in `schermate.csv` e `valori.csv` è `<pratica>/<pagina>-<NN>` (`51350695/elenco-01`); il nome del file senza estensione è lo stesso `<pagina>-<NN>`.
- **Variante** (`schermate.csv`): `destra`, `basso`, `chiuso`, `tooltip`, oppure **vuota** (schermata base o variante non descritta).

### Tabelle (separatore `;`, UTF-8 con BOM)

| File | Colonne |
|---|---|
| `pratiche.csv` | `Pratica`, `Ruolo`, `Schermate`, `Valori` |
| `schermate.csv` | `Schermata`, `Pratica`, `Pagina`, `Numero`, `Variante`, `File`, `SHA256`, `Larghezza`, `Altezza` |
| `valori.csv` | `Schermata`, `Campo`, `Chiave`, `Valore`, `Esito` |

`Campo` è il nome della colonna come lo scrive la revisione (`NDG`, `Tipo`, ...). `Chiave` è il campo canonico tra i 45 di `FIELD_KEYS`; è **vuota** per i 156 valori fuori vocabolario (tabella Garanzie, Agente proponente), che restano nella verità senza essere un bersaglio.

### Esito

| Esito | Significato |
|---|---|
| `TRASCRITTO` | valore letto sullo schermo |
| `VUOTO` | il campo c'è ed è vuoto |
| `NON VISIBILE` | il campo è fuori dallo schermo |
| `DERIVATO` | ricavato dalle altre pagine (intestazioni delle schermate di dettaglio): serve solo per le etichette |
| `PARZIALE`, `NON LEGGIBILE` | restano nella verità, non sono un bersaglio |

### Ruoli e regole dell'archivio storico

La colonna `Ruolo` di `pratiche.csv` distingue **18 pratiche di addestramento**, **2 di controllo** e **13 di test** ([ADR 0027](../docs/adr/0027-ogni-pratica-ha-un-ruolo.md)). Sei pratiche di test (`51027430`, `51886329`, `52102964`, `52136040`, `52186431`, `52196577`) hanno i valori di ogni pagina tutti sulla sua prima schermata (`<pagina>-01`).

1. **Le immagini non si modificano.** `SHA256` in `schermate.csv` dice com'erano.
2. **Il nome di una schermata è la sua chiave** in `valori.csv` e in qualsiasi OCR o modello costruito da qui. Cambiarlo è una nuova versione dell'archivio.
3. **I risultati della CLI non vanno qui:** stanno in `outputs/<cartella>/` (gitignored).

### Registro delle letture storiche sul test prima della misura finale

Nessuna delle voci seguenti ha scelto un parametro di un modello:
- **2026-11-22, confronto dei classificatori di pagine** — calcolati gli embedding delle 240 schermate senza ispezione visiva. Risultato scartato e confronto ripetuto sulle sole 20 pratiche di addestramento e controllo. Provato `frame_normalize` sulle 240 schermate. Il dettaglio dei modelli confrontati è nel registro di `a0551f0`.
- **2026-11-22, prova di OXR-1.0 e LightOnOCR-3** (ADR 0022): lettura di `51027430`.

`tools/build_dataset_archive.py` ha costruito `data/dataset/` verificando gli SHA-256 rispetto al vecchio albero rimosso il 2026-11-22 ([ADR 0027](../docs/adr/0027-ogni-pratica-ha-un-ruolo.md), commit storico `b2d4b80`).
