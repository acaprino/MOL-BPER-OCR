# 0064 — Visibilità della nota e accordo di cifre e segni

**Accettata il 2026-12-13 · Aggiornata il 2026-12-17**  
Integra 0063 accettata. Implementata in `image_ops.py`, `offline_extraction.py`, `session_frames.py` e client locale.

## Contesto

Un’anteprima di 70 caratteri su 818 poteva soddisfare il campo obbligatorio. Anche un testo interamente visibile può perdere o acquistare una cifra in funzione del ridimensionamento. Lunghezza minima, confidenza LiLT e sostituzione generalizzata con RapidOCR Small o Medium non risolvono entrambi i problemi.

## Decisione e ordine

1. Dopo l’ammissione PEF verificare titolo «Nota della richiesta», riga incorniciata dell’autore e bordo inferiore. Solo il confronto dell’intero titolo senza spazi tollera una singola modifica. L’altezza della riga autore calibra corpo e freccia. Una riga interamente visibile può bastare. Da due righe occorre espansione. Incertezza, taglio o corpo vuoto lasciano `note_della_richiesta` incompleto, senza titolo né autore.
2. Per i nuovi scatti inizialmente identificati come vista 9, anche manuali, conservare il ritaglio nativo in grigio prima del preprocess. Da 2800 px di larghezza nativa portare a 4096 il limite del lato maggiore del detector per la singola lettura, ripristinandolo sotto lo stesso lock anche in errore. Applicarlo sempre peggiorava il caso 1912 × 1012.
3. Rimappare le sole righe del corpo sull’originale, arrotondare e aggiungere due pixel nella scala finale. Ripetere OCRia-nano. Confrontare in ordine per riga gruppi numerici, segno iniziale, virgola, punto e barra tra cifre, percentuale e per mille. Tollerare gli spazi attorno alla punteggiatura. Se concordano, usare il testo originale `OFFLINE_OCR_NOTE`.
4. Gruppo diviso, riga persa nella rilettura o discordanza eliminano anche il candidato LiLT. `_note_digit_conflict` attribuito diventa `note_conflict`. Blocca anche l’emergenza. Nessuna accettazione o esclusione della singola lettura. Serve un successivo scatto valido per stessa pratica, vista, sessione e revisione. Restano distinte le regole sulle sessioni escluse e sulle normali [incompletezze](0058-nessun-export-parziale.md).

## Recupero e limiti

Nel pendente `P1` il contenuto `N1` precede lunghezza su quattro byte in ordine di rete, PNG originale e PNG preparato. `R1` conserva il segnale. Con un solo PNG, anche quando la pagina emerge solo dopo l’OCR, non si può ricostruire il nativo. Il percorso singolo conserva LiLT se coincide ignorando gli spazi, altrimenti usa le righe OCR ordinate con confidenza minima. Nessun ricalcolo dello storico.

I due passaggi condividono detector e modello. Errori uguali, righe mai rilevate e lettere sbagliate possono passare. Resta il confronto con PEF. [Esperimenti](../confronto-ocr-note.md) · [Lettore](../../tests/test_offline_extraction.py) · [Pixel](../../tests/test_session_frames.py) · [Blocchi](../../tests/test_practice_export.py)
