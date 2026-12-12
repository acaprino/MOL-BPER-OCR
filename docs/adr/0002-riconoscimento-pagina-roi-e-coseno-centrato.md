# 0002 — Confrontare le pagine DINOv2 sul contenuto della finestra

- **Stato:** Accettato
- **Data della decisione:** 2026-08-17

Il classificatore DINOv2 confronta la finestra normalizzata con i prototipi distribuiti. Prende tutta la larghezza fra il 20% e il 98% dell’altezza e la ridimensiona a 224 × 224. Sottrae il centroide dei prototipi sia alla query sia ai vettori di riferimento prima di calcolare il coseno. Con un solo prototipo usa il coseno grezzo. La soglia base è 0,35. [Classificatore](../../src/edge-agent/page_classifier.py)

## Perché servono entrambe le trasformazioni

La vecchia ROI intercettava le schede del browser. Su una striscia di 847 × 122 pixel il successivo ritaglio centrale conservava appena il 14,4% della larghezza. Cambiare geometria recuperava le pagine, ma lasciava quasi indistinguibili i punteggi. Sulle stesse nove finestre di riferimento:

| Trasformazione | Pagine corrette | Margine medio tra le prime due |
|---|---:|---:|
| Striscia superiore e ritaglio centrale | 5/9 | 0,0023 |
| Contenuto intero ridimensionato | 9/9 | 0,0036 |
| Contenuto intero e coseno centrato | 9/9 | 0,1165 |

La soglia iniziale separava i riferimenti corretti (minimo 0,664 sulle tre scale provate) da due soli sfondi sintetici (0,096 e 0,200). Il rifiuto delle finestre estranee in esercizio richiede anche il confronto con le classi di scarto e il controllo OCR. [Ammissione della cattura](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md)

## Quali esempi rappresentano una pagina

Nelle prove di agosto, mescolare ritagli da registrazione e riferimenti nelle classi pagina fece scendere il riconoscimento sui riferimenti da 9/9 a 1/9. Tenere separati i negativi in tre classi di scarto conservò il 9/9. Con prototipi costruiti solo da scatti diretti, il risultato fu 10/15 su altri scatti diretti. Anche aprire o comprimere la nota poteva cambiare la classe proposta.

Il test di regressione colloca le nove finestre di riferimento su un monitor sintetico. La prova HD separata ha misurato il DINOv2 distribuito su 134 viste dell’emulatore: 41 corrette, nessuna delle 44 con tooltip. I due risultati riguardano popolazioni diverse. [Test di inquadratura](../../tests/test_page_classifier.py) · [Confronto HD e protocollo per i nuovi modelli](0044-corpus-emulatore-hd.md)
