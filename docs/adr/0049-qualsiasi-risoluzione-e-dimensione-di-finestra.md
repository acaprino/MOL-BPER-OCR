# 0049 — Copertura di risoluzioni, DPI, zoom e dimensioni di finestra

**Requisito accettato il 2026-12-04 · Aggiornato il 2026-12-17**  
Estende 0044. Implementazione e misure parziali. La copertura universale resta da dimostrare.

## Perché misurare per forma

La distribuzione del 4 dicembre funzionava sul viewport di controllo e falliva anche in Chrome massimizzato a 1920 × 1200. Il browser reimpagina colonne, righe e barre. Ritagliare o scalare verso la proporzione di riferimento non ricostruisce informazioni fuori vista. Imporre una finestra fissa contraddice il requisito dell’operatore.

## Decisione e criteri

- Il requisito vale per riconoscimento ed estrazione, anche per future viste e applicazioni. Ogni split deve contenere rendering nativi a forme nominate e dimensioni casuali riproducibili per pratica. Includere finestre ridotte, massimizzate, scorrimento, zoom, scala Windows e riferimento 1912 × 1012. Il piano casuale copre 1024–3840 px in larghezza e 600–2100 in altezza. Estenderlo se l’uso osservato lo richiede.
- Includere negativi raggiungibili, fra cui Home, Ricerca e Note a Istruttoria secondo il catalogo misurato. Il DOM indica se un campo è visibile. Non penalizzare come omissione un valore che la finestra non mostra. Segnalare le invenzioni.
- Riprodurre prima la colonna di riferimento. Misurare poi per forma, fascia di larghezza e rapporto di aspetto. Congelare sul gruppo di selezione e riservare il test indipendente al candidato fissato. Il criterio del router è almeno il 97% di viste corrette e zero accettazioni fuori catalogo **in ogni fascia**. Per i campi la soglia per fascia rimane da stabilire.
- Distinguere riconoscimento della famiglia, vista finale dopo testo, localizzazione e campi esatti. Verificare anche la catena reale con cornici, [finestre affiancate e coperte](0001-normalizzazione-inquadratura-frame.md). Una misura del solo viewport non copre il monitor intero.

## Stato e rischi

`emulator-shapes` e gli strumenti di misura implementano il confronto per forma. Il risultato del candidato a 448 px con regole Fidi non si trasferisce alla [testa dello schermo](0071-la-testa-decide-lo-scatto.md). L’estrazione degrada alle larghezze maggiori. Per Scheda Privati la copertura storica è a una dimensione. Restano da verificare resa Windows, VDI, DPI e carico reale.

[Misure per fascia](../../models/README.md) · [Estensioni del flusso](../../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo) · [Forme](../../tests/test_window_shape_corpus.py) · [Test router](../../tests/test_dinov3_router.py)
