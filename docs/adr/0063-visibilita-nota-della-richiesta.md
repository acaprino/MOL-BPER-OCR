# 0063 — Verificare che il riquadro della nota sia visibile prima di usarne il testo

- Data 2026-12-13
- Stato accettato

## Contesto

In [EA-11](../problemi-edge-agent.md#ea-11) le due righe dell’anteprima bastavano a
soddisfare il campo obbligatorio. L’Excel conteneva 70 caratteri su 818. In
[EA-13](../problemi-edge-agent.md#ea-13) una nota breve interamente visibile restava
vuota anche quando l’OCR leggeva tutte le parole. La lunghezza del testo e la
confidenza del classificatore non distinguono i due casi.

## Decisione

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

## Conseguenze

Un riquadro assente, ambiguo, tagliato o privo di righe leggibili lascia vuoto
`note_della_richiesta`. Nella vista 9 attribuita alla pratica la lettura rimane
incompleta. L’[export](0058-nessun-export-parziale.md) resta bloccato fino a
una nuova lettura valida della stessa vista nella sessione o a una
[decisione motivata dell’operatore](0059-chiusura-letture-da-verificare.md).
L’identificazione della pratica rimane un controllo indipendente.

Il controllo riguarda l’inquadratura. Un errore OCR dentro una nota visibile può
ancora arrivare nel file. Una nuova grafica di PEF può richiedere un adeguamento
del riconoscimento del riquadro. Le letture già archiviate senza i pixel originali
rimangono invariate.

## Verifica

- [Lettore](../../tests/test_offline_extraction.py) con anteprima, ritaglio, note brevi, riquadro vuoto e varianti di titolo e bordo.
- [Guida alla pratica](../../tests/test_practice_coverage.py) con la richiesta di espandere la nota.
- [Prove con l’emulatore](../problemi-edge-agent.md#prova-delle-note-sul-simulatore) e [collaudo Windows](../playbook-edge-agent.md#collaudo-del-pacchetto-windows).
