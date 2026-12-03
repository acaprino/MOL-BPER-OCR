# 0041 — Eseguire routing ed estrazione sul desktop senza servizi remoti

- **Stato:** Accettato
- **Data della decisione:** 2026-12-02

La cattura dello schermo bancario deve funzionare su una postazione isolata. La selezione del provider resta disponibile nella CLI batch e nella GUI Tkinter. L’edge-agent PyQt6 usa esclusivamente modelli locali, anche quando viene avviato con `main.py --gui`.

## Confine operativo

| Componente | Responsabilità sul desktop |
|---|---|
| `MLPageRouter` | Riconosce la vista. Nella versione di riferimento `33c88e6` usa DINOv2 con i prototipi distribuiti. |
| `OfflineExtractionPipeline` | Il detector PP-OCRv6 individua le righe. OCRia-nano legge i ritagli con ONNX Runtime. LiLT assegna i ruoli alle parole, che il decoder ricompone nei campi canonici. |
| Preflight e pacchetto | La build include modelli, prototipi e cache del backbone. Prima della cattura il preflight controlla gli asset locali e segnala quelli mancanti o danneggiati. |
| Configurazione | `router = ml` è imposto anche con vecchi INI. Le modalità remote e l’upload HTTP sono disabilitati. Il pacchetto viene distribuito senza credenziali API. |

Il caricamento differito dei moduli condivisi consente al desktop di usare schema e normalizzatori senza inizializzare LangChain. Un ripiego remoto in caso di modello mancante invierebbe schermate fuori dalla postazione proprio quando l’operatore si aspetta elaborazione locale. [Bootstrap](../../src/edge-agent/bootstrap.py) · [Estrazione](../../src/edge-agent/offline_extraction.py) · [Modelli e packaging](0031-modello-dinov2-nel-pacchetto.md)

## Motivo della scelta del lettore

Sul controllo storico di 146 campi, OCRia-nano con il suo checkpoint LiLT ha ottenuto **142/146** campi esatti, con circa **0,52 s** per lettura su quattro core CPU. Sullo stesso controllo i percorsi RapidOCR A0 e A1 raggiungevano rispettivamente il 93,2% e il 95,2%. Sul test storico da video il candidato promosso ha ottenuto 491/544. Questi risultati spiegano la scelta del checkpoint del 2 dicembre 2026. Per i candidati successivi vale il corpus HD. [Checkpoint e risultati per popolazione](../../models/README.md) · [Protocollo HD](0044-corpus-emulatore-hd.md)

## Verifica

La suite copre avvio con vecchie configurazioni, asset mancanti, assenza di chiamate remote e catena di estrazione locale. [Modalità offline](../../tests/test_offline_only_mode.py) · [Detector, lettore e LiLT](../../tests/test_offline_extraction.py)
