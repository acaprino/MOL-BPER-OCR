# Cosa fa il progetto

Il data entrista legge le schermate della pratica di credito BPER. L’edge-agent riconosce la vista aperta, acquisisce i dati e li raggruppa in una riga per pratica PEF, anche quando la pratica è letta in più sessioni o in più giorni. L’operatore si identifica a ogni avvio, controlla e corregge i valori nella scheda **Dati estratti** ed esporta la pratica completa in un Excel versionato (`pratica-N_vK.xlsx`). Una pratica incompleta non produce file: resta in lavorazione e si riprende in seguito.

**Esempio.** Una pratica ha due garanzie. L’operatore può leggere la prima descrizione, passare alle note e tornare sulla seconda garanzia. La navigazione deve conservare quanto raccolto per quella pratica e rendere visibile la vista ancora da acquisire. La [guida al data entry](guida-pef.md) descrive le azioni e i campi di ogni schermata.

## Come si legge una schermata

L’[Edge Agent offline](adr/0041-edge-agent-solo-offline.md) usa DINOv3 per ammettere lo scatto e PP-OCRv6, OCRia-nano e LiLT per leggere i campi. La CLI e la GUI Tkinter inviano i file selezionati al provider VLM configurato. Il batch confronta i risultati con l’archivio e riporta accuratezza, tempi e costi. [Flussi](05-workflows.md)

In parallelo il progetto mantiene due percorsi per la lettura su CPU, **RapidOCR + LiLT** e **OCRia-nano-1 di LlamaIndex + LiLT**. L’OCR localizza e trascrive il testo. LiLT usa testo e posizione per attribuire ogni parola a un campo. I risultati sul controllo e le parti ancora sperimentali sono nella [guida ai due percorsi](ocr-lilt.md).

## Dove proseguire

- [Passi dell’operatore e albero di navigazione](guida-pef.md)
- [Avvio dell’applicazione](07-getting-started.md)
- [Archivio delle pratiche e valori corretti](../data/README.md)
