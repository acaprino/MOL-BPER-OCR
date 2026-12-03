# 0042 — Verificare che il frame appartenga a una vista BPER ammessa

- **Stato:** Accettato
- **Data della decisione:** 2026-12-02

Una finestra valida può mostrare Outlook, un’altra scheda del browser o una pagina BPER fuori dal processo. Il titolo della finestra serve al ritaglio. Per ammettere i dati nella pratica occorrono riscontri sul contenuto. [Selezione della finestra](0001-normalizzazione-inquadratura-frame.md)

| Momento | Controllo | Effetto del rifiuto |
|---|---|---|
| Prima dell’estrazione | Nel router DINOv2 il punteggio della pagina deve superare la soglia e distanziare il miglior prototipo `SCARTO-*` del margine configurato (default 0,10). | Il router si astiene. |
| Dopo l’OCR, prima di LiLT | Il testo deve identificare una vista PEF o Scheda Privati in ambito. Per esempio, «Nota all’istruttoria» senza «Nota della richiesta» identifica un pannello estraneo. | `NOT_BPER`, campi vuoti e nessun numero pratica. |
| Alla consegna dell’esito | Il client registra la cattura come ignorata. Il worker attende un cambiamento dei pixel. | La riga della pratica, la copertura e il contatore degli errori restano integri. |

Il margine visivo è misurato contro gli **scarti**. Fra due viste PEF autentiche che differiscono solo per un tooltip il margine osservato scendeva a 0,009: chiedere 0,10 fra le prime due pagine avrebbe escluso viste valide. Il controllo OCR copre un errore diverso, perché una pagina fuori ambito può comunque somigliare a un prototipo. Le proposte «Note» hanno inoltre una verifica sulle barre delle tabelle. [Guardia specifica per le Note](0038-evidenze-del-router.md)

## Verifica

I casi di regressione distinguono astensione del router, rifiuto OCR senza invocare LiLT e consegna di un risultato ignorato senza ricattura in ciclo. [Classificatore](../../tests/test_page_classifier.py) · [Estrazione offline](../../tests/test_offline_extraction.py) · [Ciclo della visita](../../tests/test_bper_capture_lifecycle.py)
