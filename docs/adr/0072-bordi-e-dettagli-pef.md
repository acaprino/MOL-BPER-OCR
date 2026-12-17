# 0072 — Recuperare bordi concordi e distinguere i dettagli PEF

Proposta del 16 dicembre 2026. Integra [0071](0071-la-testa-decide-lo-scatto.md) per [EA-04](../problemi-edge-agent.md#ea-04).

## Evidenza

Sul ramo aggiornato a `e7f6a26`, alcune barre interne interrompono il rettangolo stimato. Il filtro dei bordi sottili può escludere anche il bordo della finestra. Su desktop piccoli, con un pannello laterale o zoom elevato, la testa confonde il contenuto delle pagine che condividono la stessa testata.

## Scelta

1. Riprovare solo dopo che sia il monitor sia la ricerca nell’area di lavoro non hanno risolto lo scatto parziale. Cercare due bordi verticali continui con gli stessi estremi. Per una finestra libera verificare anche i due lati orizzontali e l’assenza di prolungamenti oltre gli angoli. Per una finestra affiancata o con pannello richiedere un bordo vicino al monitor, il doppio bordo del divisore, lati concordi e sovrapposizione con la testa di almeno 0,75. Il divisore può stare in qualsiasi punto del monitor: a metà, a un terzo, a un quarto. Fra i riquadri possibili vale quello che la testa copre di più. Due finestre affiancate con barre e piedi allineati possono chiudere un solo rettangolo, coperto dalla testa per meno di 0,75: allora si tiene il riquadro della testa dentro quel rettangolo. La sola barra delle applicazioni resta insufficiente.
2. La testa deve comunque indicare una pagina e concordare sull’area con IoU almeno 0,5. Solo per i dettagli PEF già ammessi si può distinguere Soggetti, Fidi o Note dal segno attivo del Navigatore o dalla posizione del testo evidenziato della scheda, in unità di altezza della barra NDG. In assenza di un segno univoco prevale la testa. La scheda centrale non è Note da Richiesta. La localizzazione tollerante a destra resta esclusa dalla firma della pratica.
3. Il log `screen_monitor.decide` conserva la lettura del modello. Se il segno visibile corregge la pagina, `screen_monitor.detail` riporta entrambe le letture. Restano invariati l’identificazione dal testo, il blocco al cambio di pratica, l’acquisizione manuale e i pesi.

## Riscontro sui sorgenti

| Nuove scene di sviluppo | Prima | Dopo |
|---|---:|---:|
| 35 libere, 74 massimizzate, 23 affiancate | 119/132 | 132/132 |
| 40 massimizzate da 1280 × 720 a 1512 × 944, quattro livelli di zoom | 23/40 | 37/40 |

Sono prove diagnostiche sulla pratica sintetica `sim-006`. Le uscite originali della testa sono state rigiocate sulle stesse immagini. Nel primo gruppo tutte le 13 finestre fermate sono recuperate. Nel secondo, nove errori di pagina e cinque blocchi sono risolti. Restano due parziali e un’astensione. Questi gruppi sono diversi dal lotto 02 dell’ADR 0071. Il [lotto multiapplicativo (serie v2 in desktop-multiapp)](../../data/desktop-multiapp/README.md) riporta separatamente il controllo sulle altre applicazioni.

### Finestre affiancate accanto a un’altra finestra

Le scene di `tools.desktop_scenes` mettono accanto a una finestra affiancata soltanto lo sfondo. Nella prova della sera del 16 dicembre la pagina occupa metà, un terzo, due terzi, un quarto o tre quarti del monitor, a sinistra o a destra. Accanto c’è una seconda finestra dello stesso programma, con le barre allineate a quelle della pagina, oppure la finestra di un altro programma. La testa è simulata dal riquadro della pagina. Il conteggio riguarda 236 scene con seed mai usati durante la correzione.

| Cornice della pagina | Prima | Dopo |
|---|---:|---:|
| Intera | 98 | 142 |
| Acquisita con un riquadro diverso dalla pagina | 61 | 39 |
| Persa | 77 | 55 |

Nessuna scena intera è peggiorata. Quattro scene prima perse ora prendono la finestra insieme al suo pannello laterale. Sugli 800 desktop di [mutui-desktop-v1](../../data/mutui-desktop-v1/README.md) nessuna delle 284 cornici delle pagine del catalogo cambia. Le regressioni sono in `test_window_finder.py`.

## Limiti

La correzione dipende dai contrasti e dalla disposizione attuale di PEF. Una variante grafica può togliere il riscontro. Una cornice del contenuto e una vera finestra sovrapposta possono avere bordi simili. Conservare casi negativi di trascinamento, copertura e barra in primo piano e verificare sul client Windows prima della distribuzione. Gli [indici delle registrazioni](../../data/recordings-index-v1/README.md) documentano cosa riprodurre nel simulatore. Rimangono fuori dal training i fotogrammi con dati reali.

Se una delle due finestre affiancate non ha bordo, il suo contenuto tocca l’altra finestra e il divisore può non vedersi. Nella prova serale la pagina resta unita all’altra finestra o va persa in 46 delle 80 scene di quel tipo, prima e dopo la correzione.

## Prova Linux del 16 dicembre

Su Xvfb 1920 × 1080 con Xfce e Chromium, il worker legge l’intero monitor con `mss`. Il simulatore esegue `careful-wide` limitato a `sim-018`. Il lettore oracolo serve a isolare decisione e inquadratura dall’OCR.

| Finestra | Soste giuste, macchina libera | Latenza mediana | Soste giuste, esecuzione concorrente |
|---|---:|---:|---:|
| Libera | 8/8 | 2,54 s | 2/8 |
| Larga sotto il pannello | 8/8 | 2,44 s | 7/8 |
| Massimizzata | 7/7 | 2,46 s | 7/7 |

Nessuna pagina errata in queste due serie. La prima esecuzione ha condiviso risorse con altri lavori per parte della prova. Le sette mancate sotto carico restano un limite di tempestività da misurare sul dispositivo di destinazione. Nella prova locale isolata precedente alla correzione la finestra libera aveva già ottenuto 8/8. Lo scambio di pagina è stato riprodotto nelle scene sintetiche più piccole. Il blocco cambio pratica è rimasto attivo. Nessuna verifica su ZIP Windows.
