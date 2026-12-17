# 0064 — Visibilità della nota e verifica di cifre e segni

**Stato** · Accettata  
**Origine** · 13/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0063

## Motivazione e scelta

Un testo apparentemente corretto può avere il bordo tagliato o un segno letto male. Verificare prima la visibilità del riquadro e poi confrontare le due letture dei valori sensibili.

## Conseguenze e limiti

Una discordanza impedisce di considerare la nota verificata. La prova deve comprendere testo lungo, segni, importi e ripresa dopo una nuova cattura.

<a id="adr-0064"></a>

## Bloccare la nota quando le due letture dei numeri divergono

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

### Recupero ed export

La [cattura in attesa](../../src/edge-agent/session_frames.py) mantiene l’intestazione
`P1`. Per una nota con due immagini il contenuto inizia con `N1\n`, lunghezza
del PNG originale su quattro byte in ordine di rete, PNG originale e PNG preparato.
Il contenuto resta nell’archivio cifrato e nella replica. Il risultato `R1`
sostituisce le immagini nello stato corrente e conserva il segnale anche al riavvio.
Gli scatti precedenti con un solo PNG seguono la lettura precedente. I risultati
storici non si rivalutano. Evitare di aprire un archivio con nuove catture in
attesa usando una versione precedente.

Una discordanza attribuita impedisce l’export della pratica, anche in recupero.
Le [decisioni per una lettura incompleta](0058-nessun-export-parziale.md#adr-0059)
restano disponibili per gli altri casi. Per la discordanza non sono disponibili
né accettazione né esclusione della singola lettura. Serve uno scatto valido
successivo della stessa vista e pratica, nella stessa sessione e revisione del
processo. Restano valide le regole sulle correzioni dell’operatore, sulle intere
sessioni escluse e sull’identificazione della pratica.

### Limiti e verifica

I due passaggi condividono modello e riquadri. Una cifra letta male due volte
nello stesso modo, una riga mai rilevata o un errore nelle lettere possono
sfuggire. Una diversa spaziatura fra cifre può richiedere un altro scatto anche
con tutte le cifre giuste. Verificare sempre la cella sul testo PEF.

Le [prove sul lettore](../../tests/test_offline_extraction.py),
sul [recupero dei pixel](../../tests/test_session_frames.py) e
sull’[export](../../tests/test_practice_export.py) accompagnano il
[collaudo sul corpus](../confronto-ocr-note.md#verifica-del-client-con-doppia-lettura).

<a id="adr-0063"></a>

## Verificare che il riquadro della nota sia visibile prima di usarne il testo

Il [lettore offline](../../src/edge-agent/offline_extraction.py) controlla la nota
dopo il riconoscimento di PEF, prima che il risultato entri nel consolidamento.
Individua il titolo «Nota della richiesta», la riga incorniciata dell’autore e il
bordo inferiore del riquadro. Per il solo titolo confronta l’intera stringa senza
spazi e ammette una lettera omessa, aggiunta o sostituita
([EA-15](../problemi-edge-agent.md#ea-15)). Questa tolleranza non identifica PEF
e non corregge il testo della nota. Il lettore usa l’altezza della riga dell’autore
come riferimento per misurare il corpo e trovare la freccia di espansione.

Una riga interamente visibile può bastare. Per due o più righe occorre il pannello
espanso. Due righe esatte in un pannello chiuso possono apparire identiche a un
testo più lungo se il browser nasconde la barra di scorrimento. In caso di dubbio
si richiede un altro scatto. La guida indica di espandere il pannello.

Se il riquadro è verificabile, il lettore confronta le righe OCR comprese tra i due
bordi con il testo scelto da LiLT, ignorando gli spazi nel confronto. Se coincidono,
conserva il valore LiLT. In caso di differenza usa le righe OCR in ordine di lettura,
con provenienza `OFFLINE_OCR_NOTE` e la confidenza più bassa fra quelle righe.
Titolo e autore restano fuori dal testo.

### Conseguenze

Un riquadro assente, ambiguo, tagliato o privo di righe leggibili lascia vuoto
`note_della_richiesta`. Nella vista 9 attribuita alla pratica la lettura rimane
incompleta. L’[export](0058-nessun-export-parziale.md) resta bloccato fino a
una nuova lettura valida della stessa vista nella sessione o a una
[decisione motivata dell’operatore](0058-nessun-export-parziale.md#adr-0059).
L’identificazione della pratica rimane un controllo indipendente.

Il controllo riguarda l’inquadratura. Un errore OCR dentro una nota visibile può
ancora arrivare nel file. Una nuova grafica di PEF può richiedere un adeguamento
del riconoscimento del riquadro. Le letture già archiviate senza i pixel originali
rimangono invariate.

### Verifica

- [Lettore](../../tests/test_offline_extraction.py) con anteprima, ritaglio, note brevi, riquadro vuoto e varianti di titolo e bordo.
- [Guida alla pratica](../../tests/test_practice_coverage.py) con la richiesta di espandere la nota.
- [Prove con l’emulatore](../problemi-edge-agent.md#prova-delle-note-sul-simulatore) e [collaudo Windows](../playbook-edge-agent.md#collaudo-del-pacchetto-windows).
