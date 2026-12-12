# 0010 — Applicare il ritaglio VLM solo ai file con inquadratura calibrata

- **Stato:** Accettato
- **Data della decisione:** 2026-08-19

Il ritaglio principale elimina il navigatore per dare più spazio ai campi. Il navigatore è dimensionato in pixel CSS. Su una cattura di 1536 × 1032 la frazione sinistra 0,18 cadeva a x=276 e tagliava l’NDG `32084406` fino a lasciare `06`. Anche il solo rapporto d’aspetto inganna: un’immagine 1280 × 1024 differisce di appena lo 0,09% dal riferimento 848 × 679.

| Ingresso della pipeline VLM | Immagine inviata al main | Immagine inviata all’anchor |
|---|---|---|
| File, aspetto entro il 5% da 848/679 e lato lungo tra 800 e 900 px | Ritaglio `CONTENT_CROP` | Fascia superiore del ritaglio |
| File fuori famiglia o immagine in memoria con impostazioni predefinite | Frame intero dopo il limite dimensionale | Stesso frame intero |

Solo l’ingresso da file abilita normalmente il controllo di taratura. L’immagine in memoria richiede un consenso esplicito del chiamante tramite `allow_content_crop`. La pipeline registra `_content_crop` e distingue i due percorsi nei ritagli di debug.

Fuori taratura, anche le bande di retry possono includere navigatore o menu. Un retry può riempire una tabella vuota con le regole di ammissione previste. Una tabella già popolata sopravvive anche se il retry propone più righe. Rimangono due limiti: un file estraneo con geometria compatibile può superare il controllo e le bande dei retry scalari possono cadere su contenuto diverso dal previsto. [Test di taratura e sostituzione delle tabelle](../../tests/test_content_crop.py) · [Ammissione dei soggetti](0019-filtro-soggetti-da-retry-su-tabella-vuota.md)
