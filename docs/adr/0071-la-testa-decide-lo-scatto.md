# 0071 — La testa dello schermo decide lo scatto automatico

- **Stato:** Proposto
- **Data della proposta:** 2026-12-16
- **Sostituisce in parte:** [0070](0070-schermo-intero-letto-per-patch.md), punto 5 («Solo osservazione») e il limite del punto 6 («finché la risposta è solo scritta nel log»)
- **Integra:** [0050](0050-vista-gestione-fidi-letta-dal-testo.md) (punto 7: nessuno scatto senza finestra inquadrata), [0065](0065-vista-elenco-letta-dal-testo.md) e [0066](0066-applicativo-pagina-e-fase-letti-dal-testo.md) (vista, fase e pagina dal testo)
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)
- **Guida tecnica:** [Riconoscere lo schermo intero](../riconoscimento-schermo-intero.md)

## Contesto

La 0070 ha messo nel desktop una testa che legge lo schermo intero per patch e dice se mostra il processo, quale pagina e dove; la sua risposta andava solo nel log. Il 16 dicembre 2026 il proprietario ha scelto «Far decidere subito alla testa»: una nuova PR in cui la testa decide se lo schermo è PEF e dove sta la pagina, sapendo che non è mai stata misurata su schermi veri, e con questo ha detto sì alle fonti delle schermate estranee della 0070.

Fino alla 0070 lo scatto automatico dipendeva dal localizzatore del router: una seconda passata di DINOv3 sul monitor cerca la finestra (`locate_window`), la sua testa da 448 px nomina la pagina nel ritaglio. Sul lotto 02 (sotto) quel percorso ha preso per pagine PEF 85 schermi di altri programmi su 150.

## Decisione

1. **La testa legge per prima.** A ogni fotogramma nuovo il client passa alla testa l'immagine che prima passava al localizzatore: la finestra che il sistema indica, oppure il monitor intero. Anche un desktop di colore uniforme va alla testa (`normalize_frame(..., skip_background=True)`), così ogni fotogramma inquadrato ha una sua lettura.
2. **Fuori dal processo: niente inquadratura.** Se la testa vede un altro programma, o la PEF senza una pagina di catalogo (Home, Ricerca), la finestra non viene cercata. Senza finestra di sistema la cattura va in pausa come per un monitor senza finestra BPER (0050); dentro una finestra di sistema il fotogramma ha il motivo del router per una pagina fuori catalogo, `SCARTO-fuori-processo`, e segue la strada che quel motivo aveva già: nessuno scatto.
3. **La pagina viene dalla testa.** Per una pagina di catalogo il router non viene interrogato: la pagina è quella della testa (Elenco, Soggetti, Gestione Fidi, Note), con la quota come punteggio. Come prima, la lettura del testo nomina la vista dentro Elenco e Gestione Fidi e può nominare la pagina dello scatto (0050, 0065, 0066).
4. **Dove sta la pagina lo dice la testa, al pixel lo dicono i bordi.** Il riquadro della testa, grosso quanto una patch, viene agganciato alle linee di cambio colore attorno (`frame_window`, la stessa funzione del localizzatore). La finestra trovata è accettata solo se si sovrappone al riquadro della testa almeno per metà (IoU ≥ 0,5, `HEAD_BOX_MIN_IOU`); altrimenti il fotogramma non è acquisito (`SCARTO-inquadratura-discorde`). La finestra parziale o coperta (`assess_visibility`) blocca lo scatto come prima.
5. **Stessi pixel, stessa decisione.** Finché i pixel della finestra trovata non cambiano, la decisione resta e la testa non rilegge. Se cambiano ma i bordi tengono e il nuovo riquadro della testa cade nella stessa finestra, la finestra resta quella e la testa decide la pagina nuova.
6. **Senza testa non si scatta da soli.** Se il router non ha la testa (file mancante o danneggiato) il client non acquisisce nulla in automatico e lo dice una volta con un avviso critico (`screen_head_unavailable`); lo scatto manuale resta. Se la lettura fallisce su un fotogramma, quel fotogramma non è acquisito e il successivo è letto di nuovo. Un router che non conosce la testa (`reads_screen_head` assente, come nei test che lo simulano) decide come con la 0070: localizzatore e router.
7. **Il log.** Ogni decisione nuova scrive `screen_monitor.decide application=… page=… share=… box=… reason=… framed=…`; `screen_monitor.shows` (esempi della 0067) resta in osservazione.

La logica pura è in `screen_decision.py` (`decide_screen`, `box_to_pixels`, `iou`); il client la usa in `BPERCaptureWorker._locate_window_in_frame` e `_detect_page`.

## Alternative scartate

- **Il localizzatore inquadra, la testa controlla.** Era il progetto di partenza. Sul lotto 02 il localizzatore non ha trovato la finestra in 49 schermi PEF su 300 (42 scartati come fuori processo dalla sua testa) e in altri 31 ha inquadrato quasi tutto il monitor (IoU con la pagina vera 0,29-0,50), dove il riquadro della testa era giusto (0,83-0,98). Agganciare il riquadro della testa ai bordi trova la finestra in quasi tutti questi casi e costa 0,16 s invece di 1,56 s.
- **Ripiegare sul router senza testa.** Un pacchetto con la testa rovinata tornerebbe in silenzio al percorso che sul lotto 02 accetta altri programmi. Meglio fermare lo scatto automatico e dirlo.
- **Un motivo nuovo per «altro programma».** Si è tenuto il motivo che il router dava già a una pagina fuori catalogo, così blocchi e avvisi restano quelli che l'operatore conosce.

## Verifica

Eseguito il 16 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo. Nessun parametro è stato scelto su questi numeri: la soglia 0,5 è fissata prima di leggerli, la testa è quella della 0070.

- **Il riquadro della testa contro il localizzatore**, sui 1.260 schermi PEF di pagine di catalogo del lotto 02 e, per il localizzatore, su 300 di essi: il riquadro agganciato ai bordi ha IoU mediano 0,96 con la pagina vera e resta sotto 0,5 in 17 casi su 1.260; il localizzatore ha IoU mediano 0,92 sulle finestre che trova, non trova nulla in 49 casi su 300 e inquadra male (sotto 0,5) in 31.
- **Il client vero sul lotto 02** (`BPERCaptureWorker._grab_raw` e `_detect_page` con il router del pacchetto, senza finestra di sistema): 150 schermi PEF e 150 di altri programmi estratti a caso (seme 11), letti con la testa che decide e con il percorso di prima.

| Percorso | Altri programmi acquisiti | PEF di catalogo acquisite | Pagina sbagliata acquisita | Bloccate come parziali | Home/Ricerca acquisite | Tempo mediano |
|---|---|---|---|---|---|---|
| Testa (questa decisione) | 0 / 150 | 92 / 136 | 0 | 40 | 0 / 14 | 0,24 s |
| Router (prima) | 85 / 150 | 106 / 136 | 12 | 25 | 1 / 14 | 1,76 s |

- **Test:** `tests/test_screen_decision.py` (decisione pura), `tests/test_bper_capture_framing.py` (pagina della testa senza router né localizzatore, riquadro agganciato ai bordi, altro programma non acquisito anche dove il router nominerebbe una pagina, PEF senza pagina fuori processo, inquadratura discorde, desktop uniforme letto dalla testa, nessuna rilettura sugli stessi pixel, testa assente con un solo avviso, lettura fallita, riga di log, scatto manuale), `tests/test_frame_normalize.py` (`skip_background`), `tests/test_dinov3_router.py` (`reads_screen_head` con testa presente, assente, danneggiata). Il finto classificatore di `tests/test_bper_capture_lifecycle.py` dichiara di non avere la testa, così quei test restano sul percorso del router che verificano.

## Limiti noti

- **Mai misurata su schermi veri.** Tutto viene dall'emulatore composto in desktop disegnati; nessun Chrome su Windows 11, nessuna postazione della banca. È il rischio che il proprietario ha accettato.
- **Finestre parziali per un pixel.** Su 136 schermi PEF 40 sono stati fermati come parziali: l'aggancio ai bordi si ferma a un pixel dal bordo del monitor o include la barra delle applicazioni, e la finestra sembra tagliata. Il percorso di prima ne ferma 25 per lo stesso motivo. Sul desktop l'operatore vede la richiesta di scoprire la finestra; va misurato su schermi veri prima di correggere l'aggancio.
- **Una pagina nuova non è vista finché la testa non è riaddestrata.** Oltre alla testa del router, una pagina o un applicativo nuovo vuole ora esempi nuovi per questa testa e una nuova misura ([guida](../riconoscimento-schermo-intero.md#aggiungere-una-pagina-o-un-applicativo)). Fino ad allora la pagina nuova è «fuori dal processo».
- **Le schermate estranee** di ScreenSpot e OmniACT mostrano programmi commerciali; le licenze delle raccolte non chiariscono il diritto sulle immagini ritratte (0070). Nel pacchetto ci sono solo pesi.
- Il lotto 02 era già stato letto una volta per la 0070; qui è riletto per misurare il percorso, non per scegliere.

## Passi successivi

1. **Schermi veri:** catturare su una postazione di collaudo le quattro pagine, Home, Ricerca e programmi d'ufficio, e leggere `screen_monitor.decide` accanto a quello che l'operatore aveva davanti.
2. **Finestre parziali:** contare sugli schermi veri quante volte una finestra intera viene fermata come parziale, poi decidere se correggere l'aggancio ai bordi del monitor.
