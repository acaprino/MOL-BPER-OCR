# 0001 — Dal monitor alla finestra PEF visibile

**Accettata il 2026-08-17 · Aggiornata il 2026-12-17**  
Integra 0042 accettata e 0072 proposta il 2026-12-16. Le regole sui bordi e sui dettagli della proposta sono presenti nel worker. Distribuzione Windows da verificare.

## Problema

Un ritaglio relativo al monitor può includere un altro programma, tagliare una tabella o confondere due finestre. Il sistema operativo può conoscere solo il contenitore remoto. Occorre localizzare il contenuto sui pixel originali e dare a deduplicazione, lettore e recupero la stessa geometria.

## Decisione e ordine dei controlli

1. `BPERCaptureWorker` usa `mss` sul monitor configurato. Se manca, attende senza catturarne un altro. Su Windows verifica la finestra in primo piano attorno al grab, esclude desktop, barra e finestre proprie, controlla il centro sul monitor e l’eventuale filtro titolo. Un cambio di sorgente rende il frame inaffidabile. `frame_normalize.py` riporta il rettangolo alle coordinate locali e tollera piccoli sconfinamenti della cornice.
2. In automatico con [testa DINOv3](0071-la-testa-decide-lo-scatto.md) passa la finestra di sistema utilizzabile oppure il monitor, anche su sfondo uniforme (`skip_background`). Su pagina ammessa `window_finder.py` aggancia il riquadro stimato alle discontinuità di colore. La sovrapposizione, area di intersezione divisa per area di unione (IoU), deve raggiungere 0,5. `assess_visibility` blocca finestre tagliate o coperte anche se riconoscibili dalla guida.
3. `frame_window_in_work_area` prova sul monitor e, in caso di taglio o aggancio al pannello superiore, nell’area di lavoro. Una linea entro 96 px dal margine che raggiunge entrambi i lati e copre almeno il 97% della larghezza identifica un possibile pannello. Nel secondo caso il risultato alternativo richiede IoU di almeno 0,5 con la testa. Solo il pannello alto può chiudere la finestra. Quello basso può nasconderla. Per le massimizzate valgono tolleranze di 6 px sui lati o in alto e 64 px in basso.
4. Se la finestra resta parziale, cercare verticali continue di uguale estensione. Per una finestra libera servono anche lati orizzontali e angoli senza prolungamenti. Per finestre affiancate servono bordo vicino al monitor, divisore doppio e lati concordi. Vale il candidato più coperto, con accordo di almeno 0,75. La frazione di schermo è libera. Se barre allineate racchiudono due finestre in un rettangolo troppo ampio, si può tenere la stima della testa contenuta al suo interno. La barra di sistema da sola non basta.
5. Solo dopo l’ammissione dei dettagli 4, 5 o 9, `visible_detail_page` può distinguerli dal Navigatore attivo o dalla posizione della scheda evidenziata rispetto all’altezza della barra NDG. La scheda centrale non identifica Note. Nel dubbio resta la pagina stimata. `screen_monitor.detail` registra la correzione senza sovrascrivere `screen_monitor.decide`. La ricerca più tollerante a destra non si estende all’[impronta di identità](0043-stato-pratica-e-blocco-cattura.md).
6. Dopo l’OCR e prima di LiLT, anche in manuale, `is_bper_ocr_screen` cerca riscontri di PEF o Scheda Privati. Esclude ad esempio Note a Istruttoria senza Nota della richiesta. `NOT_BPER` restituisce campi vuoti senza numero pratica. L’esito ignorato lascia invariati copertura, riga ed errori e impedisce la ripetizione sulla stessa visita.

## Limiti e alternative

**Finestre massimizzate e sovrapposte, beta PEF del 17 dicembre.** Per superare un falso taglio provocato dai bordi di una tabella, la stima deve coprire entrambi i lati entro 6 px e avere IoU di almeno 0,90 con l’area di lavoro. Servono un bordo inferiore sopra la barra di sistema, una linea di testata estesa e assenza di pareti verticali lunghe. Rimane il controllo ordinario di ammissione. Una finestra laterale con bordo verticale che termina sulla barra può coprire la pagina. Con due cornici sfalsate, i lati della finestra davanti, la sua testata e il fondo consentono di riconoscere una sovrapposizione anche se il perimetro complessivo sembra intero. I [test di geometria](../../tests/test_window_finder.py) includono entrambi gli orientamenti.

Titolo e rettangolo della finestra da soli non distinguono schede del browser o desktop remoto. Bordi senza contrasto possono unire due finestre, barre interne simulare occlusioni e una finestra spostata di pochi pixel sembrare intera. Il manuale può usare sfondo, localizzatore o monitor intero. Resta necessario verificare affiancamento, sovrapposizione e barra Windows su immagini indipendenti.

[Misure e casi limite](../riconoscimento-schermo-intero.md) · [Worker](../../src/edge-agent/workers/capture/bper_capture_worker.py) · [Geometria](../../tests/test_window_finder.py) · [Inquadratura](../../tests/test_bper_capture_framing.py) · [Normalizzazione](../../tests/test_frame_normalize.py)
