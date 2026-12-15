# 0065 — Leggere dal testo la vista dell'Elenco e riconoscere la pagina senza la cornice della finestra che la ospita

- **Stato:** Proposto
- **Data della proposta:** 2026-12-15
- **Integra:** [0050](0050-vista-gestione-fidi-letta-dal-testo.md), di cui cambia i punti 1 e 9 e un'alternativa scartata
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)

## Contesto

Elenco Pratiche ha tre viste nel catalogo: la tabella dei risultati con le prime colonne (1), la stessa tabella scorsa verso le ultime colonne (2) e il tooltip dell'evidenza B (3). Nel collaudo del 13 dicembre, in Edge massimizzato le tre viste sono state chiamate tutte «Colonne estese», in F11 un elenco scorso è diventato una volta «Gestione Fidi e Garanzie», e due volte la vista 3 è stata salvata come 2 ([EA-04](../problemi-edge-agent.md#ea-04)).

Il difetto si riproduce con l'emulatore e il router distribuito, senza il client. Ha due cause che si sommano.

**La testa vede ciò che la finestra disegna attorno alla pagina, che non ha mai visto in addestramento.** Il corpus contiene solo la pagina, cioè il viewport. Nel collaudo la cornice era la barra del browser, ma vale per qualsiasi programma che ospita la pagina. In una finestra la cui pagina riempie la finestra sotto una barra, il punto 9 dell'ADR 0050 faceva leggere al router l'intera finestra, barra compresa. In F11 la barra non c'è, e infatti le etichette del giro in F11 erano quasi tutte giuste.

**Le tre viste dell'Elenco sono quasi la stessa immagine.** A 1920 px di larghezza la vista 2 è la tabella spostata di 143-182 px e la vista 3 aggiunge un riquadro di circa 140 × 36 px. Sui logit della testa il margine fra una vista dell'Elenco e l'altra è fra 0 e 3, mentre quello fra la pagina e «altro BPER» è fra 14 e 28. Ogni variazione dell'inquadratura sposta quindi la vista, e ogni tanto anche la pagina.

Misura di partenza: 18 schermate dell'Elenco (due pratiche sintetiche, tre viste, finestre da 1920 × 1200, 1920 × 1072 e 1366 × 768) dentro 24 barre disegnate (quattro temi, tre altezze, con e senza barra dei preferiti), lette intere come faceva il client. Su 432 finestre la vista è sbagliata in 132: 127 volte è un'altra vista dell'Elenco e 5 volte «Gestione Fidi», sempre con la barra scura. La vista 3 è salvata come 2 in 76 finestre su 144. Anche senza barra una vista 3 a 1920 × 1072 dà un pareggio esatto fra le risposte 2 e 3.

L'ADR 0050 aveva scartato la lettura dal testo per l'Elenco perché sul controllo, fatto di sole pagine senza barra, la testa superava il 97 %. La misura non conteneva la condizione del campo.

## Decisione

1. **Il router riconosce la pagina, il lettore nomina la vista.** Le risposte 1, 2 e 3 del router valgono tutte Elenco Pratiche, come le risposte da 5 a 8 valgono Gestione Fidi (ADR 0050, punto 1). La soglia di stabilità e gli avvisi di salto usano la pagina. La cattura automatica consegna il fotogramma come vista 1 con il segnale `view_from_text`.
2. **La regola è nel lettore** (`src/edge-agent/text_views.py`, `elenco_view`), accanto a quella di Gestione Fidi. Il lettore riporta `_elenco_view` in ogni lettura, e il client lo usa solo per un fotogramma catturato come Elenco. Lo stesso vale per `_fidi_view`: prima un fotogramma dell'Elenco con il segnale avrebbe potuto prendere il nome di un tooltip di Gestione Fidi.
3. **Vista 3** quando una riga è per intero il tooltip dell'evidenza B, «Origination BSTORE». Gli altri tooltip dell'Elenco non contano: «BPI Mutui Origination Bstore» è il tooltip del codice Tipo, «Origination BSTORE Mediatori» e «Origination BSTORE Comparatori» sono di altre evidenze.
4. **Vista 1 o 2** dall'intestazione della tabella dei risultati. È la riga più in alto che contiene almeno due etichette di colonna. Se mostra `N°` oppure `Tipo` per intero è la vista 1, altrimenti è la vista 2. Sono le prime colonne a passare sotto ABI, NDG e Denom. quando si scorre, e `tipo` è un campo obbligatorio della vista 1: un fotogramma che non lo mostra non può essere una vista 1 completa. Un `Tipo` tagliato dalle colonne fisse («ipo») vale tabella scorsa. Senza intestazione leggibile resta la vista 1.
5. **I campi obbligatori sono quelli della vista letta.** Una lettura nominata vista 2 deve avere `creazione`, non i campi della vista 1.
6. **Lo scatto manuale tiene la vista scelta dall'operatore**, come per Gestione Fidi. È il rimedio quando la tabella mostra insieme le prime e le ultime colonne (vedi i limiti).
7. **Il router legge la pagina senza la barra in alto, di qualunque programma sia.** La regola non conosce il browser: non usa il suo nome né un'altezza fissa, cerca il bordo nei pixel. Dentro la finestra indicata dal sistema, quando il localizzatore trova un bordo sotto la cima della finestra, la testa classifica il ritaglio che parte da quel bordo e non più la finestra intera. Il bordo è di norma quello fra barra e pagina, ma può essere interno alla barra, per esempio fra la striscia delle schede e la barra degli indirizzi: in quel caso sopra la pagina resta una parte della barra. La memoria della finestra (dimensione e pixel della barra) resta, e riusa lo stesso ritaglio. Se il ritaglio non è una pagina del catalogo il fotogramma è rifiutato, e non prende il nome letto sulla finestra con la barra. A schermo intero, e quando il bordo non si trova, il router legge la finestra intera come prima.

La regola di `tools/view_rules.py` per l'Elenco, finora solo strumento di misura, è ora quella dell'app: lo strumento la importa. Rispetto a quella regola cambiano tre cose: la vista 3, la ricerca dell'intestazione (prima era la riga di «Denom.», che in una finestra stretta scorsa fino in fondo appartiene alla tabella sotto i risultati) e il `Tipo` tagliato.

## Indipendenza dal contenitore

Requisito del proprietario, 15 dicembre 2026: le pagine vanno riconosciute a prescindere dal browser. Il processo è multi-applicativo: oggi una parte è nel browser, domani una parte può essere un applicativo esterno su AS/400. L'agente deve riconoscere l'applicativo e ciò che contiene.

Questa decisione va in quella direzione per due aspetti e non la raggiunge per un terzo.

- **La vista viene dal testo.** Il testo della pagina è lo stesso in qualsiasi contenitore. La tabella `TEXT_VIEW_PAGES` associa a ogni pagina la sua regola, e un altro applicativo vi aggiunge le proprie.
- **Il ritaglio del punto 7 non dipende dal browser**, ma dalla forma «barra in alto con un bordo visibile».
- **La pagina viene ancora dall'immagine, e l'immagine dipende dal contenitore.** Lo mostra la misura qui sotto. Una cornice con un pannello di lato, o chiara, passa dal percorso generale del localizzatore, che questa decisione non tocca.

Misura del 15 dicembre, nel contenitore di sviluppo, con cornici disegnate e non con programmi veri: sei pagine di una pratica sintetica a 1912 × 1012 (le tre viste dell'Elenco, Soggetti, Gestione Fidi, Note) dentro sei cornici (pannello a sinistra da 48 e da 280 px sotto una barra, pannello a destra da 360 px, barra di stato in basso, cornice di un applicativo desktop con titolo, menu, bordi e barra di stato, solo pannello a sinistra) in tre temi, 108 finestre.

- **Pagina.** Giusta in 98 finestre con questa decisione e in 96 con il router di prima. Le 10 sbagliate lo erano già, e hanno due cause:
  - una pagina Note con un pannello a sinistra è chiamata «Elenco Soggetti» in 7 finestre su 9, in 6 delle quali il riquadro trovato è esatto. Nel caso controllato la testa, sul riquadro, risponde Note con punteggio 1,0. Ma dentro la finestra del sistema una pagina che tocca il bordo destro e inferiore è trattata come una finestra tagliata dal monitor, e il confronto per le finestre parziali (`classify_detailed_aligned`) risponde Soggetti;
  - un Elenco con un pannello scuro a destra è chiamato «Gestione Fidi» in 3 finestre: il riquadro comprende il pannello.
- **Riquadro.** Con le cornici scura e grigia non taglia mai la pagina: è esatto in 41 finestre su 72 e nelle altre 31 comprende una parte della cornice. Con la cornice chiara taglia la pagina in 21 finestre su 36, come prima di questa decisione, e il lettore riceve una pagina incompleta.

Riconoscere la pagina senza dipendere dal contenitore chiede una decisione a parte. Le strade sono due, non alternative: leggere dal testo anche la pagina, come qui la vista, e addestrare la testa con cornici attorno alle pagine. Un nuovo applicativo segue comunque la [procedura](../../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo): emulatore, corpus nativo, catalogo.

## Alternative scartate

- **Riaddestrare la testa su finestre con la cornice, come sola correzione.** Servirebbero cornici reali, di più programmi, temi e altezze, catturate in modo nativo: l'emulatore non le produce. Resta una strada per la pagina (vedi sopra), ma non per la vista: le tre viste resterebbero quasi la stessa immagine, come le quattro di Gestione Fidi nell'ADR 0050.
- **Togliere la barra con un ritaglio fisso.** L'altezza cambia con browser, zoom di sistema e barra dei preferiti.
- **Nominare vista 2 ogni fotogramma che mostra «Creazione».** Quando la tabella entra intera la stessa immagine vale per entrambe le viste. Nominarla 2 lascerebbe scoperta la vista 1, che ha più campi obbligatori.
- **Far valere una lettura per due viste** quando la tabella entra intera. Toglierebbe uno scatto manuale, ma cambia il significato di copertura, registro e versioni (ADR 0057, 0058). È una decisione a parte.

## Verifica

Tutte le misure qui sotto sono fatte nel contenitore di sviluppo, con l'emulatore, il router distribuito e il lettore del desktop (rilevatore e OCRia-nano). Non sostituiscono la misura sui lotti di controllo e di test su Modal, che resta da fare.

- **Prima e dopo, sulle stesse 432 finestre.** Prima: 132 viste sbagliate, 5 delle quali «Gestione Fidi». Dopo: la pagina è Elenco Pratiche in 432 su 432 e la regola nomina la vista giusta in tutte le 18 schermate. Con il solo ritaglio, senza la regola, la testa sbaglierebbe ancora 59 viste, 46 delle quali una vista 3 letta come 2: per questo servono entrambe le parti.
- **Ritaglio.** Con le barre scura, blu e grigia il localizzatore trova il bordo fra barra e pagina al pixel in 324 finestre su 324. Con la barra chiara non lo trova: in 102 finestre su 108 il router legge la finestra intera come prima, e nelle altre 6 (barra da 96 px a 1920 × 1072) restituisce un sotto-riquadro della pagina, come già faceva prima di questa decisione. Il lettore del desktop, sul fotogramma così come gli arriva in questi 108 casi (la finestra intera in 102, il sotto-riquadro in 6), nomina la vista giusta in tutti.
- **Altre pagine.** Soggetti, Gestione Fidi e Note di due pratiche a 1912 × 1012 sotto le stesse 24 barre, 144 finestre: la pagina è giusta in tutte, prima e dopo, e il ritaglio non entra mai nella pagina. Parte dall'inizio della pagina in 123 finestre e da un bordo interno alla barra in 6 (resta in alto una parte della barra da 128 px). Nelle altre 15, con la barra chiara, il localizzatore restituisce come prima un riquadro senza gli ultimi 47 px a destra.
- **Regola sul testo, emulatore.** 263 schermate di 11 pratiche sintetiche a 18 dimensioni di finestra, da 848 × 679 a 2560 × 1313, lette dal lettore del desktop: 252 viste giuste. Le 11 sbagliate non contengono la differenza: 7 viste 2 a 2560 px, dove la tabella entra intera e l'immagine è quella della vista 1, e 4 viste 3 a 848 px, dove la finestra taglia il tooltip.
- **Regola sul testo, schermate reali.** 48 schermate dell'Elenco delle pratiche di addestramento e di controllo dell'archivio (`data/dataset`), usate come riscontro di fedeltà e non come dati di un modello (ADR 0044). Le 5 con il tooltip dell'evidenza B sono vista 3. Le 9 con un altro tooltip non lo sono. Le 10 senza `N°` né `Tipo` intero in intestazione sono vista 2, le altre 33 vista 1.
- `tests/test_text_views.py`: le tre viste, le letture approssimative dell'OCR (`N` senza il grado, `Tipoγ`), il `Tipo` tagliato, gli altri tooltip, la finestra stretta scorsa fino in fondo, una riga di filtro sopra la tabella, i due formati di riquadro.
- `tests/test_offline_extraction.py`: il lettore riporta `_elenco_view`.
- `tests/test_local_extraction_client.py`: il fotogramma prende la vista letta, anche in Coda; lo scatto manuale tiene la sua; senza vista letta resta com'è e va in verifica; i campi obbligatori sono quelli della vista letta; ogni pagina usa solo la propria vista.
- `tests/test_bper_capture_lifecycle.py`: le viste 1, 2 e 3 sono consegnate come Elenco con `view_from_text`; lo scatto manuale no; la mappa mostra la vista letta.
- `tests/test_page_classifier.py`: la finestra del browser è letta senza barra, anche dalla memoria e senza una nuova ricerca; un ritaglio che non è una vista non prende il nome letto con la barra; lo schermo intero è letto intero.
- `tests/test_dinov3_router.py` e `tests/test_screen_monitor.py` (lenti, su Modal): aggiornati al nuovo ritaglio e alla pagina Elenco, **non ancora eseguiti**.

## Limiti noti

- **Tabella intera o quasi.** Se l'intestazione mostra insieme `Tipo` e `Creazione`, il fotogramma è la vista 1 e la vista 2 obbligatoria resta mancante finché l'operatore non sceglie «Risultato ricerca - Colonne estese» e preme **Acquisisci ora** ([guida](../navigazione-edge.md#se-una-lettura-non-compare-nella-pratica)). Succede a 2560 px con l'emulatore e, nelle schermate reali a circa 1915 px, in 33 casi su 48. Prima la scelta fra 1 e 2 dipendeva dall'inquadratura; ora è sempre la 1.
- **Bordo interno alla barra.** Quando il localizzatore si ferma su un bordo dentro la barra, la testa vede ancora una parte della barra. Nelle misure è successo in 6 finestre su 144 e la pagina è rimasta giusta.
- **Altri contenitori.** Vedi [Indipendenza dal contenitore](#indipendenza-dal-contenitore): pannelli laterali e cornici chiare possono ancora dare la pagina sbagliata o un ritaglio che taglia la pagina.
- **Barre chiare.** Una barra quasi bianca sopra una testata quasi bianca non dà un bordo che il localizzatore trovi. Il router legge allora la finestra intera, come prima. La vista viene comunque dal testo, ma la pagina può ancora essere sbagliata. Non è stato provato su barre reali di Chrome ed Edge.
- **Numero pratica coperto.** Nella vista 2 le colonne fisse coprono `N°`. L'attribuzione della lettura resta quella di [EA-05](../problemi-edge-agent.md#ea-05).
- **La schermata di riferimento 1** della pratica 51350695 (847 × 678) è già scorsa: non mostra `N°` né `Tipo`, e il suo valore `tipo` nell'archivio è vuoto. La regola la nomina vista 2.
- **Legenda Icone.** Una riga della finestra della legenda che fosse esattamente «Origination BSTORE» sarebbe letta come vista 3. Non è stata provata.
- **Regola non misurata sui lotti.** `tools/view_rules.py` era congelata prima della lettura del controllo (ADR 0049). La regola nuova va misurata sul controllo e, una sola volta, sul lotto di test (ADR 0027).
- Le sessioni salvate prima di questa decisione si riaprono come sono: un fotogramma già catturato come vista 2 o 3 tiene il suo nome.
