# Verifica della testa DINOv3 sulle finestre PEF piccole

**Decisione per la beta.** La [candidata](screen-head-patch.json) resta separata dagli asset del client. In validazione guadagna sette pagine, ma ne perde due che la testa distribuita accetta correttamente. Entrambe mostrano un riquadro riconoscibile e superano la soglia. La testa assegna il contenuto alla classe PEF fuori catalogo. Il vincolo di conservare ogni acquisizione valida impedisce la promozione.

## P0 · Soglia e riconoscimento

Nella versione `d6da08f`, il più piccolo contenuto utile occupava il 45,2% del monitor nell’addestramento e il 48,5% in validazione. Queste percentuali sono misure di superficie. La soglia del classificatore si applica invece alla quota di patch attribuite a PEF. Il monitor viene portato a 512 pixel di larghezza e diviso in patch da 16 pixel.

Il [confronto a pesi invariati](diagnosis.json) usa le 15 finestre piccole e tutti i 64 negativi del [lotto precedente](../../../data/pef-beta/capture-probe/manifest.jsonl). Le quindici pagine ricevono dal 31,1% al 34,7% dei voti. Si modifica solo la quota minima in memoria, conservando identici i token DINOv3 e i controlli finali del client.

| Quota minima sulla candidata precedente | Pagine complete e corrette | Mancate | Falsi scatti dopo i controlli |
|---|---:|---:|---:|
| 45,34% della candidata | 0/15 | 15 | 0/64 |
| 16,28% della distribuita | 8/15 | 7 | 0/64 |
| Quasi nulla, 10⁻⁸ | 8/15 | 7 | 0/64 |

In ciascuna prova il classificatore propone otto scatti sui negativi, poi respinti dai controlli. Con la soglia ridotta recupera sette viste dei fidi e una nota espansa. Quattro schermate di Elenco, due di Soggetti e una nota restano nella classe `pef_altra`. Il confronto diagnostico non determina la soglia nuova.

## P1 · Immagini e isolamento

Il [piano](../../../bper-emulator/desktop/plan.py) genera 360 schermate di addestramento e 60 di validazione. Per ciascuna delle sei classi aggiunge rispettivamente 60 e 10 schermate. Il browser disegna ogni pagina alla dimensione prevista. Il [catalogo](../../../data/desktop-multiapp/README.md) riporta i campi visibili, le geometrie e i motivi di esclusione. Tra i nuovi positivi ci sono 198 finestre di addestramento e 33 di validazione sotto il 45%. Gli esempi di altri applicativi servono all’astensione della testa PEF.

L’unico ingresso del trainer è [examples.jsonl](../../../data/desktop-multiapp/examples.jsonl). Le prime 3.485 righe conservano l’impronta precedente. Il fit usa 2.301 immagini e la validazione 832, con pratiche separate. Il controllo interno di 772 immagini e le raccolte storiche e di robustezza restano esclusi. Le nuove scene di prova non entrano nella selezione.

## P2 · Selezione

Con il backbone ViT-S/16 congelato sono state addestrate tre inizializzazioni della sola testa sulle patch, con uno strato nascosto di 512 unità e 12 epoche. Si riutilizzano i token precedenti verificando la proiezione, l’ordine, le griglie e le etichette delle patch. Le 420 immagini aggiuntive sono state elaborate dal backbone locale. Il campione di patch è fissato con seme zero. Le soglie sono stimate solo sulle classi di validazione con la funzione ordinaria `tune_threshold`.

La [validazione](validation.json) confronta ogni fotogramma dopo i controlli di geometria e scheda. Si ordinano le prove per regressioni puntuali, esiti non sicuri, mancate acquisizioni sui formati obbligatori e mancate acquisizioni totali. Le regressioni includono la perdita di una pagina valida, un nuovo errore e la variazione della pagina assegnata a uno scatto già errato.

| Testa | Soglia | Corrette e complete su 290 | Errate | Mancate | Ritagli non conformi | Falsi scatti su 542 | Regressioni |
|---|---:|---:|---:|---:|---:|---:|---:|
| Distribuita | 16,28% | 278 | 1 | 11 | 0 | 52 | — |
| **Seme 0** | **16,77%** | **283** | **0** | **7** | **0** | **12** | **3** |
| Seme 1 | 16,12% | 281 | 0 | 8 | 1 | 12 | 5 |
| Seme 2 | 16,93% | 282 | 0 | 8 | 0 | 12 | 4 |

Sulle 772 immagini originarie, le pagine corrette passano da 240 a 245 su 250. Sulle 60 aggiunte entrambe le teste acquisiscono correttamente 38 pagine su 40, ma le due perse sono diverse. Fra le 33 finestre piccole il totale è 31/33 per entrambe. Il riferimento 1912 × 1012 rimane a 4/4 e il gruppo delle massimizzate sale da 121 a 123 su 123.

| Schermata di validazione | Esito da esaminare |
|---|---|
| [004855 · Elenco con tooltip](../../../data/desktop-multiapp/immagini/desktop-004855.png) | La candidata perde un Elenco valido. Quota di voto 22,74%, sopra soglia. |
| [004868 · Gestione fidi](../../../data/desktop-multiapp/immagini/desktop-004868.png) | La candidata perde una pagina valida. Quota di voto 35,34%, sopra soglia. |
| [001768 · Delibere](../../../data/desktop-multiapp/immagini/desktop-001768.png) | Entrambe scattano su una pagina da ignorare. La distribuita indica Note e la candidata Soggetti. |

I 12 falsi scatti della candidata si concentrano su causale e delibere (tre ciascuna), elenco vuoto, menu e avviso (due ciascuno). Cinque delle sette mancate acquisizioni sono finestre affiancate. Le due rimanenti sono le finestre libere della tabella.

## Verifica con pesi e soglia fissati

L’impronta SHA-256 della candidata, controllata prima e dopo le prove, è `256395357de538248462a16276a5b53f963b696702026855a3c520d732a526fe`. Il [rapporto per gruppo e per eccezione](assessment.json) separa l’uscita della testa dal controllo del ritaglio. Le colonne delle pagine corrette richiedono anche l’inclusione del contenuto completo. Un falso scatto è una pagina da ignorare ammessa dal client. I due ingressi riproducono gli stessi monitor e non si sommano.

| Lotto | Ingresso | Distribuita, corrette | Candidata, corrette | Falsi scatti distribuita → candidata | Acquisizioni valide perdute |
|---|---|---:|---:|---:|---:|
| [111 precedenti](../../../data/pef-beta/desktop/manifest.jsonl) | Monitor | 57/63 | 63/63 | 0 → 0 su 48 | 0 |
| 111 precedenti | Finestra | 61/63 | 62/63 | 2 → 0 su 48 | 0 |
| [125 della diagnosi](../../../data/pef-beta/capture-probe/manifest.jsonl) | Monitor | 56/61 | 59/61 | 0 → 0 su 64 | 2 |
| 125 della diagnosi | Finestra | 60/61 | 60/61 | 4 → 0 su 64 | 0 |
| [100 inedite](../../../data/pef-beta/compact-probe/manifest.jsonl) | Monitor | 43/52 | 42/52 | 0 → 0 su 48 | 2 |
| 100 inedite | Finestra | 51/52 | 52/52 | 3 → 0 su 48 | 0 |

Il riferimento 1912 × 1012 rimane interamente corretto per entrambe le teste su entrambi gli ingressi, rispettivamente 10/10, 9/9 e 8/8. Su monitor intero le massimizzate della candidata raggiungono 39/39, 32/32 e 16/16. Per le finestre piccole il confronto richiede maggiore attenzione.

- Sul lotto della diagnosi, la candidata precedente raggiungeva 45/61 con 0/15 finestre piccole. La nuova raggiunge 59/61 e 13/15. La distribuita resta a 15/15 sulle piccole. Le due perdite sono [Elenco](../../../data/pef-beta/capture-probe/verifica-pef-05-p1.png) e [scorrimento alla data](../../../data/pef-beta/capture-probe/verifica-pef-05-p2.png) della stessa pratica.
- Sui due lotti precedenti, con la sola finestra disponibile, la candidata scambia Soggetti per Note su `holdout-probe-13-p4` e `verifica-pef-08-p4`. La distribuita si astiene su entrambi. Questi sono errori di pagina anche se la colonna delle acquisizioni valide perdute vale zero.

### Sei pratiche inedite

Con il monitor intero la testa candidata riconosce 50 delle 52 pagine prima dei controlli. Otto pagine della stessa pratica con pannello laterale sono giudicate parziali dal localizzatore, con entrambe le teste. Nell’[Elenco con pannello](../../../data/pef-beta/compact-probe/compact-pef-03-p1.png) il rettangolo stimato comincia a quota 157 px e termina a 1164 px. Con i soli pixel della finestra il client ammette tutte e otto le pagine.

Sulle 28 finestre piccole la distribuita ottiene 27 corrette e una errata. La candidata ottiene 26 corrette e due mancate. Recupera [Soggetti](../../../data/pef-beta/compact-probe/compact-pef-06-p4.png), che la distribuita interpreta come Note. Perde invece [Elenco](../../../data/pef-beta/compact-probe/compact-pef-05-p1.png) e [data](../../../data/pef-beta/compact-probe/compact-pef-05-p2.png). In entrambi i casi la quota è 40,28% e prevale la classe PEF fuori catalogo. Con la sola finestra la candidata raggiunge 28/28. In questa modalità la distribuita produce un ritaglio non conforme della nota espansa e tre scatti su finestre coperte.

Le schermate di una stessa pratica condividono geometria e contenuti. Le otto mancate acquisizioni con pannello laterale descrivono un’unica configurazione. Il campione non stima la frequenza dei difetti sul posto di lavoro. Per la prossima iterazione vanno separati il controllo dei bordi del pannello e l’addestramento sulle viste di Elenco piccole, soprattutto con la data e i tooltip. Ogni modifica richiede una nuova prova indipendente con altre pratiche.

## Riproduzione

Usare la [revisione con dati e trainer](https://github.com/acaprino/MOL-BPER-OCR/commit/74795750ba2c1d31b161c1d7bb18e893998535af) con i pesi DINOv3 locali e Python 3.12. I comandi partono dalla radice. Usare directory nuove per evitare di confondere cache di versioni diverse. Il primo comando rigenera i token da zero. La soglia è salvata nel file della testa.

```sh
python -m tools.train_screen_head embed --corpus data/desktop-multiapp --extraneous data/desktop-multiapp --out outputs/compact-tokens
python -m tools.train_pef_patch --embeddings outputs/compact-tokens --out outputs/compact-fit
python -m tools.capture_gate --candidate outputs/compact-fit/screen-head-patch.json --mode heads --source holdout --out outputs/holdout.json
python -m tools.capture_gate --candidate outputs/compact-fit/screen-head-patch.json --mode heads --source fresh --fresh data/pef-beta/capture-probe --out outputs/previous-probe.json
python -m tools.capture_gate --candidate outputs/compact-fit/screen-head-patch.json --mode heads --source fresh --fresh data/pef-beta/compact-probe --out outputs/compact-probe.json
```

Per ripetere la sola misura si può sostituire il valore di `--candidate` con `models/pef-beta/compact/screen-head-patch.json`. Il comando `heads` registra misure e confronti. L’esito del processo da solo non certifica la promozione. Per la prova di soglia si legge la testa precedente `models/pef-beta/screen-head-patch.json` e si usa `dataclasses.replace` sul solo attributo `min_share`, con i tre valori di [diagnosis.json](diagnosis.json). Il confronto interessa i positivi sotto 0,45 di superficie e tutti i negativi della prova da 125 monitor.

Per riprodurre le 100 immagini in una cartella separata si usa `python bper-emulator/desktop/capture_probe.py --compact-check --out outputs/compact-probe`. Quando la data è già visibile nell’Elenco massimizzato a 2560 pixel, lo scorrimento orizzontale darebbe lo stesso PNG. Il piano evita di conteggiarlo due volte. Rigenerare questi stessi casi non crea un nuovo test indipendente.

**Limiti.** Le immagini provengono dal simulatore. Le prove usano il modello reale su fotogrammi statici e i controlli condivisi dal client. Non includono una sessione Windows dal vivo, l’accodamento, la continuità fra pratiche o la lettura OCR completa. Nessuna modifica ai pesi di LiLT o del client, nessuna beta Windows prodotta.
