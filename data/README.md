# Indice dei dati

Per verificare DINOv3 dopo l'addestramento, apri il [lotto 01 di desktop sintetici](genai-desktop-v1/README.md).
Per addestrare la testa del router e scegliere le soglie usa i [corpus nativi su Modal](#corpus-nativi-su-modal).

## Raccolte versionate in Git

| Raccolta | Che cosa contiene | A cosa serve | Limiti |
|---|---|---|---|
| [`processo-mutui-v1/`](processo-mutui-v1/README.md) | Grafo, cronologia video e [atlante locale](processo-mutui-v1/indice.html) con 900 schermate | Consultare 81 nodi e 233 passaggi, risalire al video e aprire i casi | I collegamenti simulati sono distinti dai riscontri. L’indice aggregato ha usi diversi per lotto |
| [`mutui-desktop-v1/`](mutui-desktop-v1/README.md) | 800 PNG nativi del simulatore, 48 pratiche, incluso Word fra gli esempi esterni | Addestramento, validazione e controllo della testa DINOv3 | Split per pratica, nessun fotogramma reale. Il DOM non certifica l’OCR |
| [`recordings-index-v1/`](recordings-index-v1/README.md) | Indice locale degli 11 video Git LFS in `recordings/`, schede, pratiche, tempi, campi e applicativi | Analisi del processo e fedeltà del simulatore | Dati reali esclusi dai corpus, intervalli automatici da verificare |
| [`desktop-multiapp-v2/`](desktop-multiapp-v2/README.md) | 100 nuovi desktop, incluse 18 simulazioni Word e 18 di terminali 5250 | Robustezza e falsi positivi | Dati sintetici, lotto già esaminato |
| [`genai-desktop-v1/`](genai-desktop-v1/README.md) | 100 PNG sintetici, manifest, indice visivo e rapporto | Test di robustezza di DINOv3 su desktop completi. Verifica applicativo, pagina e rifiuto dei distrattori | Le 46 pratiche PEF sono note al training. Tenere separato il risultato dal test cieco. Esclusi fit, taratura, OCR e LiLT |
| [`dataset/`](dataset/) | Archivio storico con 240 schermate reali di 33 pratiche e tre tabelle CSV | Documentare schermate, campi, varianti e ruoli. Ricostruire la storia delle misure e confrontare localmente l'emulatore con le fonti ammesse | Dati bancari. Vietato inviarli a servizi esterni. Le pratiche di ruolo `test` restano riservate |
| [`fonti/`](fonti/2026-11-27-referente/README.md) | Risposta della referente del 27 novembre 2026, 31 schermate originali e impronte SHA-256 | Ricostruire passaggi e significato dei campi nella [guida PEF](../docs/guida-pef.md) | Dati reali a uso documentale locale, esclusi dai dataset e dai prompt |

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

Nello stesso volume, `genai-desktop-v1/` replica solo i 100 PNG sintetici e il loro manifest.
Le radici `emulator-*` restano invariate. Per le misure su finestre casuali e i lotti
sigillati consulta la [guida al training](../src/training/README.md).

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

Le misure storiche dei due percorsi OCR + LiLT sono documentate separatamente. [Confronto dei modelli](../docs/ocr-lilt.md)

## Nomi

- **Pratica:** il numero di pratica (`51350695`), come sta sull'intestazione della scheda Soggetti.
- **Schermata:** `<pagina>-<NN>`, con `NN` a due cifre e la schermata base della pagina per prima. Pagine: `elenco`, `soggetti`, `gestione-fidi`, `note`, `scheda-privati`. L'id in `schermate.csv` e `valori.csv` è `<pratica>/<pagina>-<NN>` (`51350695/elenco-01`); il nome del file senza estensione è lo stesso `<pagina>-<NN>`.
- **Variante** (`schermate.csv`): `destra`, `basso`, `chiuso`, `tooltip`, oppure **vuota**. Vuota vuol dire schermata base o variante non descritta: alcune schermate sono state consegnate solo numerate e non si sono aperte per classificarle.

## Tabelle (separatore `;`, UTF-8 con BOM)

| File | Colonne |
|---|---|
| `pratiche.csv` | `Pratica`, `Ruolo`, `Schermate`, `Valori` |
| `schermate.csv` | `Schermata`, `Pratica`, `Pagina`, `Numero`, `Variante`, `File`, `SHA256`, `Larghezza`, `Altezza` |
| `valori.csv` | `Schermata`, `Campo`, `Chiave`, `Valore`, `Esito` |

`Campo` è il nome della colonna come lo scrive la revisione (`NDG`, `Tipo`, ...). `Chiave` è il campo canonico tra i 45 di `FIELD_KEYS`; è **vuota** per i 156 valori fuori vocabolario (tabella Garanzie, Agente proponente), che restano nella verità senza essere un bersaglio.

## Esito

| Esito | Significato |
|---|---|
| `TRASCRITTO` | valore letto sullo schermo |
| `VUOTO` | il campo c'è ed è vuoto |
| `NON VISIBILE` | il campo è fuori dallo schermo |
| `DERIVATO` | ricavato dalle altre pagine (intestazioni delle schermate di dettaglio): serve solo per le etichette |
| `PARZIALE`, `NON LEGGIBILE` | restano nella verità, non sono un bersaglio |

## Ruoli

La colonna `Ruolo` di `pratiche.csv` distingue **18 pratiche di addestramento**, **2 di controllo**
e **13 di test** ([ADR 0027](../docs/adr/0027-ogni-pratica-ha-un-ruolo.md)).
I ruoli descrivono l'archivio storico. Nel ciclo DINOv3 corrente si usano i corpus sintetici
indicati sopra. Le schermate reali restano locali e le pratiche di test restano chiuse.

Sei pratiche di test (`51027430`, `51886329`, `52102964`, `52136040`, `52186431`, `52196577`) hanno i valori di ogni pagina tutti sulla sua prima schermata (`<pagina>-01`): la suddivisione per schermata si farà quando si potranno guardare.

## Regole

1. **Le immagini non si modificano.** `SHA256` in `schermate.csv` dice com'erano.
2. **Il nome di una schermata è la sua chiave** in `valori.csv` e in qualsiasi OCR o modello costruito da qui. Cambiarlo è una nuova versione dell'archivio.
3. **I risultati della CLI non vanno qui:** stanno in `outputs/<cartella>/`.

## Registro: le pratiche di test lette prima della misura finale

Chi legge la misura finale deve sapere cosa è già stato visto. Nessuna delle voci ha scelto un parametro di un modello.

- **2026-11-22, confronto del classificatore di pagine (DINOv2 e DINOv3):** sono stati calcolati gli embedding delle 240
  schermate, comprese quelle delle 13 pratiche di test, e un'accuratezza aggregata che le includeva. Nessuna immagine è stata
  guardata; il risultato è stato scartato e rifatto sulle sole 20 pratiche di addestramento e controllo. Lo stesso giorno
  `frame_normalize` è stato fatto girare su tutte le 240 per vedere se riconosceva la finestra.
- **2026-11-22, prova di OXR-1.0 e LightOnOCR-3** (altra sessione, ADR 0034): lettura di `51027430`.

## Come è stato costruito

`tools/build_dataset_archive.py` ha letto la verità corrente e le schermate del vecchio albero (lotti, versioni `v3.x`, OCR e run) e le ha riscritte con questi nomi, verificando che ogni immagine avesse la stessa impronta. Il vecchio albero è stato tolto il 2026-11-22 (ADR 0032) e resta nella storia git al commit `b2d4b80`: `git show b2d4b80:data/README.md` ne spiega la disposizione. `src/training` costruisce il dataset da qui (`python -m training.dataset --archive data/dataset ...`, vedi `src/training/README.md`).

## Fuori dall'archivio: `data/fonti`

`data/fonti/<data>-<origine>/` conserva materiale ricevuto e non modificato che documenta l'applicativo ma non entra nell'addestramento: nessuna riga di `valori.csv` viene da lì. Oggi contiene la [risposta della referente del data entry del 27/11/2026](fonti/2026-11-27-referente/README.md), con dati reali come le schermate dell'archivio.
