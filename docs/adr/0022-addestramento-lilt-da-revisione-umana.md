# 0022 — Lettura offline e supervisione di LiLT sulle parole OCR

**Accettata il 2026-10-16 · Aggiornata il 2026-12-17**  
Integra le alternative rifiutate 0034 (22 novembre) e 0036 (24 novembre). La scelta del pacchetto segue [0041](0041-edge-agent-solo-offline.md).

## Problema e catena attiva

Valori corretti e testo effettivamente letto possono divergere. Un’etichetta assegnata alla parola sbagliata insegna al modello a confermare errori. Il desktop deve funzionare su CPU isolata e conservare coordinate e provenienza.

`image_ops.preprocess_for_ocr` applica Lanczos in base al lato corto (×1,5 sotto 900 px, ×1,25 sotto 1100, altrimenti scala invariata), maschera di contrasto e autocontrasto. La dimensione è una stima, non una lettura dei DPI. `offline_extraction.py` usa RapidOCR con PP-OCRv6 per trovare le righe e OCRia-nano latino ONNX per leggerle. Dopo il controllo PEF, LiLT assegna ruoli e il [decoder](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) ricostruisce i campi. Per [Note](0064-doppia-lettura-nota.md) può servire anche il nativo.

## Addestramento e valutazione

1. Separare testo OCR e verità. Le revisioni umane spiegano i bundle storici. Per i nuovi candidati usare il [DOM nativo](0044-corpus-emulatore-hd.md). Supervisionare parole esatte con geometria verificata, incluse celle multiriga ordinate visivamente. Mascherare conflitti nella sola regione incerta. Nelle note, data di validazione, scadenza e tipo operazione si possono allineare le parole corrette in ordine e mascherare le altre. Nessun riquadro inventato per assenze. `N/D` letterale è un valore.
2. Separare per pratica e legare corpus e ordine delle classi all’impronta. Inizializzare da LiLT pubblico con testa nuova per evitare contaminazione da pesi di origine incerta. Tenere uniti sottotoken della parola e intestazione con blocco FIDI. Aumenti geometrici e numerici, preservando gli zeri delle migliaia, solo sulle copie di training.
3. Scegliere l’epoca per campi interi corretti, poi F1 delle parole senza nota e F1 totale. Sul test congelato contare anche campi misurabili esclusi dalla loss per OCR errato. Disponibilità OCR, F1 e correttezza finale rispondono a domande diverse. Un campo assente dal test rimane da verificare.

## Alternative e limiti

Il checkpoint locale con OCRia-nano e LiLT dedicato ha superato i percorsi storici RapidOCR A0/A1 sul controllo. Precede il protocollo sintetico e non implica un nuovo training. LightOnOCR era troppo lento su CPU, OXR non individuava le tabelle applicative, Surya non è stato provato per vincoli di licenza da chiarire. ScreenVLM perdeva valori letterali e spesso saturava la generazione. Riaprire con evidenze sul costo CPU, disponibilità di runtime adatto, qualità e licenze. La prova del 22 novembre ha consultato una pratica riservata e limita l’indipendenza della misura.

[Confronti e provenienza](../ocr-lilt.md) · [Checkpoint](../../models/README.md) · [Allineamento](../../tests/test_training_alignment.py) · [Finestre LiLT](../../tests/test_training_model.py) · [Lettore](../../tests/test_offline_extraction.py)
