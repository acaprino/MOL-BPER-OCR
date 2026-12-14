# 0064 — Bloccare la nota quando le due letture dei numeri divergono

- Data 2026-12-13
- Stato accettato

## Contesto

Il [controllo del riquadro](0063-visibilita-nota-della-richiesta.md) può riuscire
anche se manca una cifra in una riga visibile. Il [confronto dei lettori](../confronto-ocr-note.md)
ha riprodotto due errori diversi con OCRia-nano. L’immagine preparata perde una
cifra a 1912 × 1012. Sull’originale ne compare una in più a 2845 × 1966.
Sostituire il riconoscitore con RapidOCR Small o Medium ha prodotto più errori
numerici sulle stesse schermate.

## Decisione

1. Per i nuovi scatti della vista 9, automatici e manuali, conservare il fotogramma
   della finestra già normalizzata in scala di grigi, prima di ingrandimento,
   contrasto e nitidezza. Il router continua a lavorare sull’immagine abituale.
2. Sull’immagine preparata usare lo stesso rilevatore RapidOCR. Da 2800 pixel
   di larghezza **nativa** portare il limite del lato maggiore a 4096 per la
   singola lettura. Ripristinare il limite precedente sotto lo stesso blocco
   di inferenza, anche su errore. Applicare 4096 a tutte le finestre peggiorava
   [il controllo a 1912 × 1012](../problemi-edge-agent.md#ea-16).
3. Dopo la verifica di PEF e del riquadro, riportare le coordinate delle sole
   righe del corpo sull’originale. Arrotondare e applicare i due pixel di margine
   nella scala di destinazione. Leggere con lo stesso OCRia-nano offline.
4. Confrontare per riga i gruppi numerici in ordine. Conservare segno iniziale,
   virgola, punto e barra tra cifre, percentuale e per mille. Tollerare gli spazi
   attorno alla punteggiatura. Un gruppo diviso, una riga persa nella rilettura o
   una discordanza impediscono di scegliere uno dei due testi. In caso di accordo,
   usare le righe originali con provenienza `OFFLINE_OCR_NOTE`.
5. In caso di discordanza scartare anche il candidato LiLT per
   `note_della_richiesta`. Salvare il segnale `_note_digit_conflict`. Una volta
   attribuita alla pratica, la lettura rimane in Coda come `note_conflict`.
   L’operatore deve [riacquisire la nota](../navigazione-edge.md#se-la-coda-indica-nota--verifica-cifre-e-segni).

## Recupero ed export

La [cattura in attesa](../../src/edge-agent/session_frames.py) mantiene l’intestazione
`P1`. Per una nota con due immagini il contenuto inizia con `N1\n`, lunghezza
del PNG originale su quattro byte in ordine di rete, PNG originale e PNG preparato.
Il contenuto resta nell’archivio cifrato e nella replica. Il risultato `R1`
sostituisce le immagini nello stato corrente e conserva il segnale anche al riavvio.
Gli scatti precedenti con un solo PNG seguono la lettura precedente. I risultati
storici non si rivalutano. Evitare di aprire un archivio con nuove catture in
attesa usando una versione precedente.

Una discordanza attribuita impedisce l’export della pratica, anche in recupero.
Le [decisioni per una lettura incompleta](0059-chiusura-letture-da-verificare.md)
restano disponibili per gli altri casi. Per la discordanza non sono disponibili
né accettazione né esclusione della singola lettura. Serve uno scatto valido
successivo della stessa vista e pratica, nella stessa sessione e revisione del
processo. Restano valide le regole sulle correzioni dell’operatore, sulle intere
sessioni escluse e sull’identificazione della pratica.

## Limiti e verifica

I due passaggi condividono modello e riquadri. Una cifra letta male due volte
nello stesso modo, una riga mai rilevata o un errore nelle lettere possono
sfuggire. Una diversa spaziatura fra cifre può richiedere un altro scatto anche
con tutte le cifre giuste. Verificare sempre la cella sul testo PEF.

Le [prove sul lettore](../../tests/test_offline_extraction.py),
sul [recupero dei pixel](../../tests/test_session_frames.py) e
sull’[export](../../tests/test_practice_export.py) accompagnano il
[collaudo sul corpus](../confronto-ocr-note.md#verifica-del-client-con-doppia-lettura).
