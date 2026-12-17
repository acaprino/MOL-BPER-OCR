# 0075 — Simulatore mutui, 366 esercizi e chiusura del data entry

**Proposta del 2026-12-17 · Aggiornata il 2026-12-17**  
Integra 0074 proposta e usa il [grafo operativo](0073-grafo-mutui-e-desktop.md). Percorso F3 implementato. Criteri didattici da confermare con MOL.

## Contesto e decisione

I 48 casi delle catture ripetevano dodici famiglie. Calcolare separatamente in JavaScript nota, fido e matrice rendeva indistinguibili anomalie volute ed errori accidentali. Il percorso multiapplicativo separa la generazione dei dati dall’esecuzione degli esercizi e dal catalogo SQLite per OCR.

- `bper-emulator/mutui.py` genera i 366 esercizi con un seme per versione, seme di pubblicazione e progressivo. Importi in centesimi. `mutui_plan.py` lega fonti, destinazioni, difformità intenzionali ed esiti. `mutui_check.py` ricontrolla identità, formule, relazioni e riproducibilità byte per byte. I pesi delle famiglie e i posti per casi rari hanno finalità didattica.
- HTTP e HTML autonomo usano il medesimo JSONL verificato per versione, cardinalità e SHA-256. La guida mostra risultati attesi. La pagina mantiene una copia in memoria per chiave, incluse quattro varianti indipendenti. Alternare casi preserva le modifiche locali. Il reset del caso è distinto da una consultazione.
- Documenti, facsimili PDF, dati, note e difformità sono sintetici. Le dodici anomalie di audit, la linea mancante, il limite LTV e le deroghe consentono di provare blocchi e rientri. La somiglianza con una registrazione riguarda lo scenario. Un facsimile generico permette un confronto di impaginazione, senza provare il contenuto della fonte.

## Vincoli dell’esercitazione

Lo studio di una pagina non produce effetti. Ogni transizione effettiva, anche dalla guida, verifica lo stesso arco. Prima della chiusura confrontare dati del modulo, fido, durata, proposta e primo richiedente. Bozze, anomalie aperte, differenze o restituzioni pendenti possono bloccarla. Si richiedono copia aggiornata della nota, matrice corrente, tipo di allegato e attributo coerenti col caso.

La matrice è un file OOXML locale con celle di testo. Salvare i dati invalida la precedente. Il confronto sui byte del file scaricato riproduce il gesto di imbarco senza servizio di upload, a costo di rifiutare anche un file risalvato con metadati differenti. Un semplice CSV perderebbe questa verifica. L’inoltro aggiorna lo storico Q-Task mantenendo lo stato PEF. Nessuna chiamata alla banca.

## Separazione e questioni aperte

`workflow(capture_only=True)` conserva le prime 48 chiavi del lotto preesistente. I 366 casi, le varianti e i fotogrammi dei filmati non diventano dati di addestramento. Una nuova acquisizione richiede provenienza distinta. La scelta dell’analogo precede la misura visiva per evitare selezioni favorevoli. [Confronto e lacune](../processo-operativo-data-entry.md#confronto-con-le-registrazioni) e risposte MOL devono chiarire anomalie, criteri di chiusura ed esiti reali.

[Catalogo e rigenerazione](../../bper-emulator/README.md#catalogo-dei-366-esercizi) · [Test catalogo](../../tests/test_mutui_catalog.py) · [Azioni](../../tests/browser/bper_mutui.cjs) · [Confronto](../../tests/test_bper_confronta_mutui.py)
