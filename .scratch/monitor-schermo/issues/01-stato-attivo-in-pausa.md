# 01 — Stato del processo: attivo e in pausa

**Stato:** implementata e verificata su Modal (03/12/2026: 1671 passed fast lane, 0 xfailed; 99 passed slow+lifecycle+UI)

**Bloccato da:** nessuno (non dipende dalla scelta del modello)

## Cosa consegna

La guida alla navigazione dice se il processo è attivo o in pausa. Ridurre il browser a icona o passare a un'altra applicazione mette in pausa senza errori e senza avvisi; al ritorno il processo torna attivo e il numero della pratica viene ricontrollato come oggi.

## Criteri di accettazione

- [x] Con una pagina di PEF riconosciuta lo stato è «attivo».
- [x] Con il browser ridotto a icona lo stato è «in pausa» e la guida non mostra un errore di cattura.
- [x] Con un'altra applicazione davanti, rifiutata dal riconoscitore, lo stato è «in pausa».
- [x] Al ritorno su PEF lo stato torna «attivo».
- [x] I cinque test del ciclo di cattura scritti il 02/12/2026 passano e perdono il segno di fallimento atteso.
- [x] Nessun test esistente è stato modificato; la suite veloce su Modal resta verde.
- [x] La scheda di guida mostra la pausa con un testo suo.
