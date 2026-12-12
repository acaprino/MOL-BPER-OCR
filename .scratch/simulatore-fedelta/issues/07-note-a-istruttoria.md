# 07 — Note a istruttoria

**Bloccato da:** 03

## Cosa consegna

La scheda «Note a Istruttoria» si apre e mostra una nota che comincia come quella della richiesta.

## Criteri di accettazione

- [x] La pagina ha «Precedente nota all'Istruttoria» con tre aree, «Nota all'istruttoria» con autore e data, «Note al quadro fidi e garanzie» e le due aree del patrimonio.
- [x] Il testo comincia con le righe della nota della richiesta e prosegue con «Note BPI Mutui:».
- [x] La verità non attribuisce a questa pagina il campo della nota della richiesta.
- [x] Un test afferma che la scheda attiva e il titolo del riquadro distinguono le due pagine.

## Esito

Fatto il 28/11/2026 nel simulatore (detail.js `istruttoriaPanel`). Due test nel browser. Il quarto criterio vale per la
pagina del simulatore (scheda attiva e titolo diversi, nessun campo); la prova che il riconoscitore dell'edge-agent non
la scambi per la vista 9 è un lavoro sull'agent, non sul simulatore: si fa con una prova dal vivo su questo PC.
