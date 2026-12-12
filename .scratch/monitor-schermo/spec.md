# Monitor dello schermo in tempo reale — specifica

Data: 02/12/2026. Stato: bozza da confermare. Fonte dei requisiti: le richieste del responsabile del progetto in questa sessione. Fonte dei fatti: il codice al commit `a88ebf5`, gli ADR 0001, 0008, 0030, 0041 e 0042, e le prove su Modal del 02/12/2026.

Le voci segnate **(proposta, da confermare)** sono scelte mie con un valore di partenza: non sono state decise dal responsabile.

## Problem Statement

L'edge-agent oggi guarda la finestra in primo piano e poi si chiede se è BPER. Questo regge solo nel caso semplice: Chrome locale, finestra intera, niente altro davanti.

- **Non sa dove si trova l'applicativo.** Prende il rettangolo che il sistema operativo dà alla finestra in primo piano. Dentro un desktop remoto quella finestra è la sessione intera, non il browser al suo interno. Senza il rettangolo del sistema operativo trova la finestra solo se attorno c'è uno sfondo uniforme.
- **Non regge la finestra ridimensionata o parziale.** Il riconoscimento è tarato su una finestra di una sola forma. Per le finestre ridimensionate la documentazione prescrive oggi lo scatto manuale.
- **Non distingue la pausa dall'errore.** Se l'operatore riduce Chrome a icona, la guida mostra un errore di cattura e chiede di verificare il monitor. L'operatore non ha sbagliato nulla.
- **Non dice se c'è attività da acquisire.** Non esiste una risposta unica alla domanda «in questo momento a schermo c'è l'applicativo, sì o no?». La risposta è sparsa fra titolo della finestra, margine del classificatore e controllo sul testo dopo la lettura.
- **Conosce un solo applicativo, in un solo elenco piatto di pagine.** Il data entry di una pratica sarà una sequenza di applicativi aperti uno dopo l'altro. Oggi c'è solo il primo (PEF di BPER nel browser), ma il motore non ha il concetto di «applicativo di interesse».

Conseguenza per l'operatore: deve tenere la finestra come l'agent se l'aspetta, e quando si allontana un momento riceve avvisi che non lo riguardano.

Misura del 02/12/2026 su Modal, ciclo di cattura vero con il riconoscitore attuale, le nove schermate di riferimento composte in un monitor 1920×1080:

| Scena | Pagine acquisite con il loro nome | Che cosa arriva all'estrazione |
|---|---|---|
| Finestra su scrivania uniforme | 9 su 9 | la finestra |
| Finestra su scrivania non uniforme, con un'altra applicazione dietro | 0 su 9 | il monitor intero |
| Finestra dentro un desktop remoto | 0 su 9 | la sessione remota intera |
| Finestra per un decimo fuori dal bordo del monitor | 0 su 9 riconosciute | nulla |

## Solution

Un **monitor dello schermo** che lavora di continuo, separato dall'estrazione dei dati. A ogni fotogramma dà una **lettura dello schermo**:

1. se è visibile un applicativo di interesse, e quale;
2. in quale rettangolo preciso del monitor;
3. se è visibile per intero o solo in parte;
4. quale pagina del processo mostra;
5. lo **stato del processo**: *attivo* oppure *in pausa*.

L'operatore può spostare, ridimensionare, coprire in parte o ridurre a icona il browser, usarlo dentro un desktop remoto, fare altro e tornare. L'agent segue: acquisisce quando la pagina è leggibile, resta in pausa senza avvisi quando l'applicativo non c'è, riprende da solo al ritorno e ricontrolla il numero della pratica prima di attribuire nuovi dati.

Un solo modello fa tutto il riconoscimento (dove, quale applicativo, quale pagina). Applicativi e pagine sono dati: immagini di riferimento, non codice. Oggi il catalogo ha una voce sola, PEF di BPER.

## User Stories

1. Come operatore, voglio che l'agent riconosca PEF ovunque sia sul monitor, così non devo posizionare la finestra in un punto preciso.
2. Come operatore, voglio lavorare con il browser dentro un desktop remoto, così uso la postazione che la banca mi dà.
3. Come operatore, voglio lavorare con il browser del mio sistema operativo, così il comportamento è lo stesso del desktop remoto.
4. Come operatore, voglio ridimensionare la finestra del browser, così la affianco ad altre finestre.
5. Come operatore, voglio che l'agent riconosca la pagina anche quando la finestra è coperta in parte o esce dal bordo del monitor, così la guida non si perde.
6. Come operatore, voglio che una pagina visibile solo in parte non venga acquisita, così nessun campo nascosto risulta vuoto senza che io lo sappia.
7. Come operatore, voglio un'indicazione chiara quando la pagina è riconosciuta ma non tutta visibile, così so che devo scoprirla.
8. Come operatore, voglio ridurre a icona il browser senza ricevere un errore, così posso fare altro.
9. Come operatore, voglio passare a un'altra applicazione o a un'altra scheda del browser senza ricevere un avviso, così la mia posta non genera rumore.
10. Come operatore, voglio vedere che l'agent è «in pausa», così so che non sta acquisendo e che non ha perso nulla.
11. Come operatore, voglio che l'agent riprenda da solo quando torno su PEF, così non devo premere nulla.
12. Come operatore, voglio che al ritorno l'agent ricontrolli il numero della pratica, così i dati non finiscono nella pratica sbagliata se nel frattempo ne ho aperta un'altra.
13. Come operatore, voglio che una schermata che non è PEF non venga mai acquisita, così nel foglio non entrano dati estranei.
14. Come operatore, voglio che una schermata che è PEF non venga mai scartata in silenzio, così non devo ripetere una vista credendola già presa.
15. Come operatore, voglio che nel dubbio l'agent rilegga invece di decidere, così un fotogramma ambiguo non costa né un dato sbagliato né un dato perso.
16. Come operatore, voglio un messaggio quando il dubbio dura, così so che devo rendere la pagina più leggibile.
17. Come operatore, voglio che la guida mi dica su quale pagina del processo mi trovo, così so che cosa manca.
18. Come operatore, voglio che l'agent non rallenti il computer mentre controlla lo schermo, così continuo a lavorare.
19. Come responsabile del progetto, voglio una sola risposta alla domanda «c'è attività da acquisire a schermo?», così il comportamento è spiegabile.
20. Come responsabile del progetto, voglio un solo modello per tutto il riconoscimento, così c'è un solo pezzo da distribuire, misurare e aggiornare.
21. Come responsabile del progetto, voglio che il modello sia scelto con una misura sulle stesse immagini, così la scelta non è un'opinione.
22. Come responsabile del progetto, voglio che il modello scelto si possa distribuire nel pacchetto, così non ci sono vincoli di licenza scoperti dopo.
23. Come responsabile del progetto, voglio che l'agent resti del tutto offline, così la decisione dell'ADR 0041 non cambia.
24. Come responsabile del progetto, voglio aggiungere domani un secondo applicativo fornendo le sue immagini di riferimento, così il flusso di data entry cresce senza riscrivere il motore.
25. Come responsabile del progetto, voglio che ogni applicativo sia un passo dichiarato del flusso di una pratica, così l'agent saprà in futuro che dopo PEF viene il passo successivo.
26. Come responsabile del progetto, voglio che le 13 pratiche di test restino chiuse, così la misura finale resta valida.
27. Come sviluppatore, voglio che la localizzazione avvenga in un punto solo, prima di ogni altro consumo del fotogramma, così nessun ritaglio lavora su un'inquadratura diversa.
28. Come sviluppatore, voglio leggere nel log rettangolo, punteggi e motivo di ogni decisione del monitor, così ricostruisco perché una pagina non è stata presa.
29. Come sviluppatore, voglio sostituire il modello senza toccare il resto, così un modello migliore si prova con una sola modifica.
30. Come sviluppatore, voglio che i prototipi di un'altra geometria o di un altro modello vengano rifiutati, così un aggiornamento a metà non riconosce pagine a caso.
31. Come sviluppatore, voglio test che falliscono oggi per il comportamento mancante, così l'implementazione ha un traguardo verificabile.
32. Come sviluppatore, voglio che i test valgano per qualunque modello, così non vanno riscritti dopo la scelta.

## Implementation Decisions

### La lettura dello schermo

- Ogni fotogramma produce una lettura con: applicativo (o nessuno), rettangolo sul monitor, visibilità (intera, parziale, assente), pagina (o nessuna), esito (presente, assente, incerto) e i punteggi che lo motivano.
- **Tre esiti, non due.** *Presente*: si procede. *Assente*: pausa. *Incerto*: non si acquisisce e non si scarta, si rilegge al fotogramma successivo. Se l'incertezza dura oltre 5 secondi la guida lo dice all'operatore **(proposta, da confermare)**.
- **Priorità fra i due errori.** Non acquisire mai una schermata estranea viene prima di non perdere una schermata vera; la seconda è coperta dalla rilettura, non da soglie più larghe **(proposta, da confermare)**.

### Dove si trova l'applicativo

- L'applicativo si trova dal contenuto del fotogramma. Il rettangolo che il sistema operativo dà alla finestra in primo piano diventa un indizio per cercare prima lì, non la verità.
- La localizzazione sta dove oggi sta la normalizzazione dell'inquadratura: alla cattura, prima di deduplica, riconoscimento della pagina ed estrazione (vincolo 13, ADR 0001). Nessun consumatore ricava ritagli da un fotogramma non localizzato.
- Il rettangolo trovato si conserva. A ogni fotogramma si fa un controllo leggero che l'applicativo sia ancora lì; la ricerca completa parte solo quando il controllo fallisce o cambia la sorgente.
- Il rettangolo è la finestra del browser, come nelle immagini di riferimento di oggi **(proposta, da confermare)**. L'alternativa è il solo contenuto della pagina, che non dipende dal browser ma obbliga a rifare tutte le immagini di riferimento.
- Tempi di partenza **(proposta, da confermare)** su 4 core senza scheda grafica: controllo leggero entro 150 ms, ricerca completa entro 1,5 s, pausa e ritorno riconosciuti entro 1 s.

### Stato del processo

- Due stati oggi: **attivo** (applicativo di interesse visibile) e **in pausa** (nessun applicativo di interesse visibile: browser ridotto a icona, altra applicazione davanti, altra scheda).
- La pausa non è un errore: nessun avviso, nessun fotogramma acquisito, nessun conteggio di errori.
- Il ritorno dalla pausa richiede di nuovo il numero della pratica prima di attribuire dati (vincolo 15). Questo comportamento esiste già e non cambia.
- Lo stato compare nella guida alla navigazione, che è già il canale con cui l'agent dice all'operatore che cosa vede. Rettangolo e punteggi vanno solo nel log (vincolo 15).
- Una pagina di PEF non riconosciuta non è una pausa: l'applicativo c'è, il processo resta attivo e la pagina resta «non riconosciuta».
- Il passaggio al passo successivo del flusso (un secondo applicativo) non si costruisce ora. Lo stato è pensato per riceverlo: il flusso di una pratica è un elenco ordinato di passi, oggi di un solo elemento.

### Visibilità parziale

- Una pagina visibile in parte viene riconosciuta e mostrata nella guida, ma non acquisita finché non è intera **(proposta, da confermare)**. Motivo: i campi nella parte nascosta risulterebbero vuoti senza segnale.

### Un solo modello

- Un solo modello produce le tre risposte: dove, quale applicativo, quale pagina. Non convivono due modelli di riconoscimento, nemmeno in transizione: il vincitore sostituisce quello attuale.
- La lettura del testo che l'agent fa già per estrarre i campi resta una conferma indipendente prima dell'estrazione, com'è oggi (ADR 0042). Appartiene all'estrazione e non conta come secondo modello di riconoscimento.
- Il modello sta dietro un'unica interfaccia, così la sostituzione tocca un punto solo. Tutte le immagini di riferimento si ricalcolano con il modello scelto e portano la sua geometria; quelle di un'altra geometria vengono rifiutate (ADR 0030).
- La scelta si fa con la misura descritta nel documento di selezione del software, non in questa specifica.

### Applicativi come dati

- Un applicativo di interesse è una voce di catalogo: nome, passo nel flusso della pratica, pagine, immagini di riferimento. Aggiungerne uno non richiede addestramento.
- Oggi il catalogo ha una voce: PEF di BPER nel browser. Nessun altro applicativo viene descritto, riconosciuto o estratto.

### Vincoli che restano

- Agent del tutto offline, pesi distribuiti nel pacchetto, nessun download a tempo di esecuzione (ADR 0041).
- Licenza del modello compatibile con uso commerciale e ridistribuzione dei pesi.
- Solo le 20 pratiche di addestramento e controllo per misure e tarature.

### Comportamenti fissati dall'ADR 0042 e toccati da questa specifica

- Nessun test esistente va modificato.
- Cambia ciò che la guida mostra con il browser ridotto a icona: oggi «errore» con la richiesta di verificare il monitor, domani «in pausa». L'interruzione del contesto e il salto del fotogramma restano.
- Cambia chi decide che una finestra estranea non è PEF: oggi il margine contro le classi di scarto più il controllo sul testo, domani la lettura dello schermo con il controllo sul testo come conferma. Lo stato «ignorata · schermata non BPER» della coda resta.
- Queste due modifiche chiedono un ADR nuovo (0043), da scrivere quando le voci «da confermare» sono decise.

## Testing Decisions

- Un buon test qui osserva solo ciò che esce dal ciclo di cattura: lo stato di navigazione emesso e i fotogrammi consegnati all'estrazione. Non osserva soglie, nomi interni o il modello usato.
- **Giunzione 1, ciclo di cattura con riconoscitore finto.** Stato del processo: attivo su pagina riconosciuta, in pausa con browser ridotto a icona, in pausa con un'altra applicazione davanti, pausa non segnalata come errore, di nuovo attivo al ritorno. Precedente: i test del ciclo di vita della cattura già presenti.
- **Giunzione 2, ciclo di cattura con riconoscitore vero.** Le nove schermate di riferimento composte in un monitor: scrivania uniforme (controllo, passa già), scrivania non uniforme con un'altra applicazione dietro, finestra dentro un desktop remoto, finestra in parte fuori dal monitor. Si verifica che la pagina arrivi all'estrazione con il suo nome e inquadrata sulla finestra. Precedente: i test lenti del classificatore di pagina.
- I test nuovi sono scritti prima del codice e segnati come fallimenti attesi rigorosi: la suite resta verde, e il giorno in cui il comportamento esiste il segno va tolto o il test fallisce.
- **Finestra ridimensionata.** Non si prova scalando uno screenshot: un browser vero ridispone il contenuto. La verità viene dal simulatore aperto in Chrome su Modal a più dimensioni di finestra. Fa parte della misura dei candidati e del relativo ticket, non dei test di oggi.
- **Misura dei candidati.** Stesse immagini per tutti, una riga anche per la soluzione attuale. Non è un test della suite: è uno strumento che produce una tabella.
- **Corpus.** Solo pratiche con ruolo di addestramento o controllo; l'archivio dà la pagina di ogni schermata. Per le schermate estranee (posta, fogli di calcolo, altre schede) non esiste oggi un insieme con etichette affidabili: è una lacuna dichiarata.
- Tutti i test girano su Modal, mai sulla macchina locale.

## Out of Scope

- Qualunque applicativo diverso da PEF di BPER: nessun riconoscimento, nessuna estrazione, nessuna immagine di riferimento.
- Il passaggio automatico da un applicativo al successivo nel flusso della pratica.
- La lettura dei campi: riconoscitore del testo e modello dei campi non cambiano.
- Nuove schede o nuovi dati nell'interfaccia oltre allo stato «in pausa» nella guida.
- L'uso delle 13 pratiche di test.
- L'ADR 0043: si scrive dopo la conferma delle proposte.

## Further Notes

- **Da confermare dal responsabile**: priorità fra i due errori; pagina parziale riconosciuta ma non acquisita; rettangolo come finestra del browser; i tre tempi; la soglia di 5 secondi sull'incertezza.
- **Rischio principale della scelta del modello**: distinguere pagine quasi uguali. L'ADR 0042 registra pagine di PEF simili fra loro fino a 0,991. Un modello che localizza bene ma confonde quelle pagine non soddisfa «un solo modello per tutto».
- **Misura delle pagine (02/12/2026)**, nel documento di selezione: con un vettore solo per schermata DINOv3 ViT-S/16 è il migliore (da 0 a 3 pagine sbagliate su 144, contro 5–11 del modello di oggi). È un indizio forte, non la scelta: dove si trova l'applicativo e se c'è non sono misurati per nessuno. Le varianti di una pagina non sono state misurate: l'archivio non le etichetta in modo affidabile.
- **DINOv3**: il responsabile ha accettato la DINOv3 License il 02/12/2026 per misurare. Per distribuire i pesi serve un parere legale.
- **Materiale già presente**: il repository ha un generatore di composizioni con rettangolo noto, una misura di localizzazione e 2.145 fotogrammi reali etichettati (`tests/fixtures/frames`). La misura fatta con questi strumenti è nel documento di selezione: i due DINOv3 trovano la finestra in 71–72 immagini su 72; i bordi entro il 4% chiedono una seconda passata.
- **Finestre grandi** (visto sul simulatore, non su una sessione reale): una pagina ridisposta in una finestra grande è in gran parte vuota. La regola che cerca il rettangolo più simile in media alle pagine ne inquadra solo il blocco denso (circa un terzo dell'area a 1912×1012), con entrambi i modelli. La localizzazione del prodotto deve tenerne conto.
- **Sfondi reali**: nei fotogrammi di sessione l'applicativo è dentro una condivisione di schermo, e alcuni fotogrammi etichettati «vuoto» mostrano la PEF sotto un popup.
- **Scelta ristretta (02/12/2026)**: il responsabile prosegue solo con DINOv3 ViT-S/16 e DINOv3 ConvNeXt-Tiny. Fra i due non c'è ancora un vincitore: decide la misura del «dove», che il primo tentativo non ha dato (documento di selezione).
- **Ingrandimento**: le schermate dell'archivio non hanno tutte lo stesso ingrandimento, e quelle larghe sono catturate dentro una sessione VDI. I riferimenti zona per zona vanno pensati per più ingrandimenti.
- **EUPE**: non scaricato. La sua licenza ammette solo usi non commerciali; il responsabile dichiara un uso interno non rivenduto; se questo basti è una valutazione legale.
- **File locali scritti**: questa specifica, il documento di ricerca sui modelli, il documento di selezione e i ticket nella stessa cartella. Sono bozze fuori dal controllo di versione.
