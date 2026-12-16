# 0071 — La testa dello schermo decide lo scatto automatico

- **Stato:** Proposto
- **Data della proposta:** 2026-12-16
- **Sostituisce in parte:** [0070](0070-schermo-intero-letto-per-patch.md), punto 4 (che cosa succede senza testa o con una lettura fallita), punto 5 («Solo osservazione») e il limite del punto 6 («finché la risposta è solo scritta nel log»)
- **Integra:** [0050](0050-vista-gestione-fidi-letta-dal-testo.md) (punto 7: nessuno scatto senza finestra inquadrata) e [0065](0065-vista-elenco-letta-dal-testo.md) (vista dal testo)
- **Cambia:** [0066](0066-applicativo-pagina-e-fase-letti-dal-testo.md): quando il testo non nomina la pagina, lo scatto tiene quella della testa e non più quella del router
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)
- **Guida tecnica:** [Riconoscere lo schermo intero](../riconoscimento-schermo-intero.md)

## Contesto

La 0070 ha messo nel desktop una testa che legge lo schermo intero per patch e dice se mostra il processo, quale pagina e dove; la sua risposta andava solo nel log. Il 16 dicembre 2026 il proprietario ha scelto «Far decidere subito alla testa»: una nuova PR in cui la testa decide se lo schermo è PEF e dove sta la pagina, sapendo che non è mai stata misurata su schermi veri, e con questo ha detto sì alle fonti delle schermate estranee della 0070.

Fino alla 0070 lo scatto automatico dipendeva dal localizzatore del router: una seconda passata di DINOv3 sul monitor cerca la finestra (`locate_window`), la sua testa da 448 px nomina la pagina nel ritaglio. Sul lotto 02 (sotto) quel percorso ha preso per pagine PEF 85 schermi di altri programmi su 150.

## Decisione

1. **La testa legge per prima.** A ogni fotogramma automatico nuovo il client passa alla testa l'immagine che prima passava al localizzatore: la finestra che il sistema indica, oppure il monitor intero. Anche un desktop di colore uniforme va alla testa (`normalize_frame(..., skip_background=True)`), così ogni fotogramma automatico inquadrato ha una sua lettura. Lo scatto manuale su un desktop uniforme è inquadrato dal rilevatore dello sfondo, come prima, senza leggere la testa.
2. **Fuori dal processo: niente inquadratura.** Se la testa vede un altro programma, o la PEF senza una pagina di catalogo (Home, Ricerca), la finestra non viene cercata. Senza finestra di sistema la cattura va in pausa come per un monitor senza finestra BPER (0050); dentro una finestra di sistema il fotogramma ha il motivo del router per una pagina fuori catalogo, `SCARTO-fuori-processo`, e segue la strada che quel motivo aveva già: nessuno scatto.
3. **La pagina viene dalla testa.** Per una pagina di catalogo il router non viene interrogato: la pagina è quella della testa (Elenco, Soggetti, Gestione Fidi, Note), con la quota come punteggio. Come prima, la lettura del testo nomina la vista dentro Elenco e Gestione Fidi e può nominare la pagina dello scatto (0050, 0065, 0066); se non la nomina, lo scatto tiene la pagina della testa, dove la 0066 teneva quella del router.
4. **Dove sta la pagina lo dice la testa, al pixel lo dicono i bordi.** Il riquadro della testa, grosso quanto una patch, viene agganciato alle linee di cambio colore attorno (`frame_window`, la stessa funzione del localizzatore). La finestra trovata è accettata solo se si sovrappone al riquadro della testa almeno per metà (IoU ≥ 0,5, `HEAD_BOX_MIN_IOU`); altrimenti il fotogramma non è acquisito (`SCARTO-inquadratura-discorde`). La finestra parziale o coperta (`assess_visibility`) blocca lo scatto come prima.
5. **Stessi pixel, stessa decisione.** Finché i pixel della finestra trovata non cambiano, la decisione resta e la testa non rilegge. Se cambiano ma i bordi tengono e il nuovo riquadro della testa cade nella stessa finestra, la finestra resta quella e la testa decide la pagina nuova.
6. **Senza testa non si scatta da soli.** Se il router non ha la testa (file mancante o danneggiato) il client non acquisisce nulla in automatico e lo dice una volta con un avviso critico (`screen_head_unavailable`), anche quando la finestra è inquadrata senza la testa su uno sfondo uniforme; la prima di queste decisioni scrive `screen_monitor.decide` con `reason=SCARTO-testa-non-disponibile` (come al punto 7, la riga torna solo quando la decisione cambia). Lo scatto manuale resta ed è inquadrato come prima della testa: sfondo uniforme o localizzatore, e senza finestra trovata il monitor intero (0050, punto 7); lo stesso vale per uno scatto manuale di uno schermo che la testa non nomina, e in quel caso la decisione tenuta per i pixel precedenti viene buttata, così il fotogramma automatico seguente è letto di nuovo dalla testa. Se la lettura fallisce su un fotogramma, quel fotogramma non è acquisito e il successivo è letto di nuovo. Un router che non conosce la testa (`reads_screen_head` assente, come nei test che lo simulano) decide come con la 0070: localizzatore e router.
7. **Il log.** Ogni decisione nuova scrive `screen_monitor.decide application=… page=… share=… box=… reason=… framed=…`; `screen_monitor.shows` (esempi della 0067) resta in osservazione.

La logica pura è in `screen_decision.py` (`decide_screen`, `box_to_pixels`, `iou`); il client la usa in `BPERCaptureWorker._locate_window_in_frame` e `_detect_page`.

## Alternative scartate

- **Il localizzatore inquadra, la testa controlla.** Era il progetto di partenza. Su 263 schermi di pagine di catalogo del lotto 02 il localizzatore non ha trovato la finestra in 15 (8 scartati come fuori processo dalla sua testa, 7 non riconosciuti) e in altri 33 ha inquadrato male, spesso quasi tutto il monitor (IoU con la pagina vera sotto 0,5), dove il riquadro grezzo della testa era già vicino alla pagina (IoU 0,68-0,98). Agganciato ai bordi, il riquadro della testa arriva a un IoU mediano di 0,91 in quei 33 casi e di 0,98 nei 15, e costa 0,14 s di mediana invece di 1,59 s su quei 263 schermi. Le 34 Home e Ricerca che il localizzatore scarta sono scartate anche dalla testa.
- **Ripiegare sul router senza testa.** Un pacchetto con la testa rovinata tornerebbe in silenzio al percorso che sul lotto 02 accetta altri programmi. Meglio fermare lo scatto automatico e dirlo.
- **Un motivo nuovo per «altro programma».** Si è tenuto il motivo che il router dava già a una pagina fuori catalogo, così blocchi e avvisi restano quelli che l'operatore conosce.

## Verifica

Eseguito il 16 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo. Nessun parametro è stato scelto su questi numeri: la soglia 0,5 è fissata prima di leggerli, la testa è quella della 0070.

- **Il riquadro della testa contro il localizzatore**, su 1.260 dei 1.440 schermi PEF del lotto 02 estratti a caso (seme 7): 1.108 pagine di catalogo e 152 Home e Ricerca. Il localizzatore è misurato su 300 schermi PEF estratti a caso, di cui 263 pagine di catalogo: il riquadro agganciato ai bordi ha IoU mediano 0,96 con la pagina vera e resta sotto 0,5 in 16 casi su 1.108; il localizzatore ha IoU mediano 0,92 sulle 248 finestre che trova, non trova nulla in 15 casi e inquadra male (sotto 0,5) in 33.
- **Il client vero sul lotto 02** (`BPERCaptureWorker._grab_raw` e `_detect_page` con il router del pacchetto, senza finestra di sistema): 150 schermi PEF e 150 di altri programmi estratti a caso (seme 11), letti con la testa che decide e con il percorso di prima.

| Percorso | Altri programmi acquisiti | PEF di catalogo acquisite | Pagina sbagliata acquisita | Bloccate come parziali | Home/Ricerca acquisite | Tempo mediano |
|---|---|---|---|---|---|---|
| Testa (questa decisione) | 0 / 150 | 92 / 136 | 0 | 40 | 0 / 14 | 0,24 s |
| Router (prima) | 85 / 150 | 106 / 136 | 12 | 25 | 1 / 14 | 1,76 s |

- **Test:** `tests/test_screen_decision.py` (decisione pura, soglia di metà sovrapposizione da entrambi i lati), `tests/test_bper_capture_framing.py` (pagina della testa senza router né localizzatore, riquadro agganciato ai bordi, altro programma non acquisito anche dove il router nominerebbe una pagina, PEF senza pagina fuori processo, inquadratura discorde, desktop uniforme letto dalla testa, nessuna rilettura sugli stessi pixel, testa assente con un solo avviso, anche su un desktop uniforme, lettura fallita, riga di log, scatto manuale anche senza testa o di uno schermo che la testa non nomina, sempre inquadrato; dopo uno scatto manuale un altro programma non è inquadrato dal localizzatore; uno scatto manuale non preso non lascia la pagina di prima sui pixel nuovi; pagina nuova nella stessa finestra riletta; finestra tenuta quando i bordi tengono; finestra tagliata dal bordo del monitor non acquisita; inquadratura discorde dentro una finestra di sistema; `MLPageRouter` che passa la decisione al classificatore), `tests/test_frame_normalize.py` (`skip_background`), `tests/test_dinov3_router.py` (`reads_screen_head` con testa presente, assente, danneggiata). Il finto classificatore di `tests/test_bper_capture_lifecycle.py` dichiara di non avere la testa, così quei test restano sul percorso del router che verificano.

## Limiti noti

- **Mai misurata su schermi veri.** Tutto viene dall'emulatore composto in desktop disegnati; nessun Chrome su Windows 11, nessuna postazione della banca. È il rischio che il proprietario ha accettato.
- **Finestre intere fermate come parziali.** Su 136 schermi PEF 40 sono stati fermati come parziali, ma nessuna finestra del lotto è tagliata o coperta. Nella maggior parte (finestre massimizzate o a metà schermo) l'aggancio si ferma a un pixel dal bordo del monitor o comprende la barra delle applicazioni; in qualche finestra libera un lato è giudicato coperto, o l'aggancio va oltre la finestra fino all'angolo del monitor. Il percorso di prima ne ferma 25. Sul desktop l'operatore vede la richiesta di scoprire la finestra; va misurato su schermi veri prima di correggere l'aggancio.
- **Una pagina nuova non è vista finché la testa non è riaddestrata.** Oltre alla testa del router, una pagina o un applicativo nuovo vuole ora esempi nuovi per questa testa e una nuova misura ([guida](../riconoscimento-schermo-intero.md#aggiungere-una-pagina-o-un-applicativo)). Fino ad allora la pagina nuova è «fuori dal processo».
- **Le schermate estranee** di ScreenSpot e OmniACT mostrano programmi commerciali; le licenze delle raccolte non chiariscono il diritto sulle immagini ritratte (0070). Nel pacchetto ci sono solo pesi.
- Il lotto 02 era già stato letto una volta per la 0070; qui è riletto per misurare il percorso, non per scegliere.

## Passi successivi

1. **Schermi veri:** catturare su una postazione di collaudo le quattro pagine, Home, Ricerca e programmi d'ufficio, e leggere `screen_monitor.decide` accanto a quello che l'operatore aveva davanti.
2. **Finestre parziali:** contare sugli schermi veri quante volte una finestra intera viene fermata come parziale, poi decidere se correggere l'aggancio ai bordi del monitor.
