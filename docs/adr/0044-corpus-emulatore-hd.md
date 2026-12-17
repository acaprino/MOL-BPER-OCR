# 0044 — Provenienza nativa e separazione per pratica dei corpus PEF

**Accettata il 2026-12-03 · Aggiornata il 2026-12-17**  
Decisione autonoma. [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) estende le dimensioni. [0077](0077-desktop-multiapp.md) regola gli ingressi della testa dello schermo.

## Problema e scelta

Video compressi, ritagli e schermate reali non consentono di riprodurre esattamente vista, tooltip e valori visibili. Per i nuovi modelli di lettura PEF generare PNG nativi dall’emulatore e ricavare verità e stato di visibilità dal DOM. Le registrazioni e le [revisioni storiche](0027-ogni-pratica-ha-un-ruolo.md) documentano cosa riprodurre e come interpretare vecchie misure. Restano fuori dai nuovi corpus.

## Invarianti implementati

1. Il manifest mantiene provenienza, pratica, geometria e impronta. Separare le pratiche prima delle varianti. Escludere immagini identiche e identità cliente condivise fra split. Ritagli OCRia-nano e copie aumentate ereditano il ruolo della schermata.
2. La risoluzione di rendering è distinta da quella del tensore. `emulator-hd-v1` usa 1912 × 1012 per PEF e 1920 × 945 per Scheda Privati. Gli ingressi DINO a 224 o 448 px si calcolano dopo la cattura. Il riferimento HD permette di confrontare candidati, senza imporre quella finestra agli operatori.
3. Per i corpus nativi scegliere checkpoint e soglie sul controllo. LiLT tiene separato il bundle di test del candidato congelato. In `desktop-multiapp` questo ruolo di selezione si chiama validazione, mentre `controllo` identifica il test. Il rendering composito e le fonti pubbliche per applicazioni estranee riguardano il riconoscimento visivo. Non forniscono verità di campo a OCRia-nano o LiLT.

## Conseguenze e limiti

Le pipeline di generazione e i lettori del manifest consentono di risalire al rendering. L’emulatore condivide grafica e font fra split. Un buon test sintetico non dimostra l’efficacia in banca e il cambio di protocollo non sostituisce retroattivamente i pesi esistenti.

[Comandi](../../src/training/README.md) · [Confronti HD](../../models/README.md) · [Test corpus](../../tests/test_emulator_hd_corpus.py) · [Benchmark](../../tests/test_dino_router_benchmark.py)
