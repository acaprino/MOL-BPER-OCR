# 0038 — Rifiutare una falsa pagina Note quando sono visibili intestazioni tabellari

- **Stato:** Accettato
- **Data della decisione:** 2026-11-26

## Decisione e misure storiche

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
