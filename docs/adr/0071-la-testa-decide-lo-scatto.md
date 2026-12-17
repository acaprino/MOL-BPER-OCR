# 0071 — Decisione dello scatto automatico su finestra o monitor

**Proposta del 2026-12-16 · Aggiornata il 2026-12-17**  
Integra 0067 e 0070, proposte. Il 16 dicembre il proprietario ha scelto di usare subito la testa e ha accettato le fonti esterne indicate. Il codice realizza questa scelta. Lo stato formale resta proposto e manca il riscontro su postazione bancaria.

## Perché cambiare

Il localizzatore seguito dalla classificazione di un ritaglio può scegliere l’intero monitor, perdere la pagina o accettare programmi estranei. Un vettore globale confonde la cornice con il contenuto e non localizza la pagina. La stessa inferenza DINOv3 fornisce sia un vettore globale per diagnosi sia vettori locali per decidere.

## Responsabilità nel percorso automatico

1. `MLPageRouter` delega a `DINOv3PageClassifier.observe_screen`. `shows_nothing` scarta prima dell’inferenza i frame quasi vuoti (deviazione standard sotto 2 in grigio a 256 px di larghezza). In questo caso mancano entrambe le risposte. Sulla finestra di sistema utilizzabile o sul monitor si conserva la proporzione a larghezza 512, con altezza a multipli di 16 entro 2048. Il backbone congelato produce un token globale e un token per patch 16 × 16.
2. **Confronto per esempi.** `screen_recognizer.py` confronta il vettore globale DINOv3 con quelli di `screen-references.json` (826 esempi, 670 PEF e 156 esterni). Registra in `screen_monitor.shows` l’etichetta più frequente fra i cinque esempi più simili. Se tutti indicano Fidi e la testa propone Soggetti, il worker valuta Soggetti. Il voto non autorizza, corregge o blocca lo scatto e non sostituisce una testa assente.
3. **Proposta di scatto.** `screen_head.py` applica `screen-head.json` (384 → 512, ReLU, sei uscite). La quota di patch con classe vincente diversa da zero deve raggiungere `min_share` (circa 0,16276 nell’asset presente). Vince la somma delle probabilità sulle sole patch del processo. Righe e colonne con almeno metà delle presenze della più piena delimitano la zona. La quota è il punteggio, non una probabilità di lettura corretta.
4. **Ammissione.** Per programma estraneo o PEF senza pagina di catalogo, come Home e Ricerca, il worker si astiene. Dentro una finestra di sistema usa `SCARTO-fuori-processo`. Per Elenco, Soggetti, Fidi o Note, `screen_decision.decide_screen` confronta la zona con il rettangolo in pixel. Senza zona o sotto IoU 0,5 vale `SCARTO-inquadratura-discorde`. `screen_monitor.decide` conserva l’esito del modello ai cambiamenti. La precedente riga `screen_monitor.head` riguardava la fase di osservazione.
5. **Invio.** `BPERCaptureWorker` applica [visibilità e dettagli](0001-normalizzazione-inquadratura-frame.md), [blocco pratica](0043-stato-pratica-e-blocco-cattura.md) e [stabilità](0014-acquisizione-per-visita-con-esito.md). A pixel invariati riusa la decisione. Su immagine nuova rilegge la pagina e può riusare i bordi se tengono e concordano con la nuova zona. Solo dopo lo scatto l’[OCR](0050-vista-gestione-fidi-letta-dal-testo.md) può precisare o correggere la vista.

## Errori e alternative

- I router privi della capacità di leggere lo schermo (metodo assente o risposta indeterminata) possono usare il localizzatore e il classificatore DINOv3 del ritaglio da 448 px di `dinov3-router.json`. Qui e nell’allineamento delle viste parziali il catalogo può vietare Note quando compaiono tre intestazioni tabellari allineate. Il veto è distinto dai controlli sulla testa di schermo. La perdita della testa attesa non attiva questo percorso. In manuale il localizzatore può inquadrare la pagina scelta dall’operatore.
- `reads_screen_head()` falso per testa attesa ma assente o corrotta ferma l’automatico anche su sfondo uniforme. Primo avviso critico `screen_head_unavailable` e motivo `SCARTO-testa-non-disponibile`. Un errore transitorio scarta il singolo frame. La scelta manuale resta disponibile e non lascia una decisione vecchia sui pixel nuovi.
- La testa di schermo versionata precede [desktop-multiapp](0077-desktop-multiapp.md). Aggiungere esempi o una voce di catalogo da soli non abilita lo scatto su una nuova applicazione. Servono classi, addestramento e misura su pratiche separate.

## Limiti e riscontri

Il lotto 02 è stato riusato per sviluppare l’area di lavoro. Errori su piccoli monitor e dettagli simili, falsi blocchi e latenza sotto carico restano aperti. Le misure Linux con lettore oracolo isolano il riconoscimento visivo. Non attestano estrazione, diritti sulle immagini commerciali o rilascio Windows.

[Guida e confronti](../riconoscimento-schermo-intero.md) · [Decisione](../../src/edge-agent/screen_decision.py) · [Test della soglia](../../tests/test_screen_decision.py) · [Test della testa](../../tests/test_screen_head.py) · [Asset](../../tests/test_shipped_screen_head.py) · [Worker](../../tests/test_bper_capture_framing.py)
