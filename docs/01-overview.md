# Panoramica del progetto

MutuiOnline BPER estrae i dati che un operatore legge nelle schermate di Nuova PEF e della Scheda Privati. Il risultato finale nell’edge-agent è un Excel versionato per pratica PEF, con una riga che unisce tutte le sessioni che l’hanno letta, scritto solo quando la pratica è completa. Le righe senza numero PEF restano raggruppate per NDG normalizzato nella sessione. Per una singola pratica si possono acquisire più volte la stessa pagina o lo stesso campo.

## Tre modi di lavorare

| Ingresso | Come arriva la schermata | Cosa si ottiene |
|---|---|---|
| CLI | Immagini in una cartella, con valori attesi | Risultati per schermata, accuratezza per campo e costo stimato delle chiamate |
| Desktop Tkinter | File selezionati dall’utente | Estrazione a video, esportazione e valutazione facoltativa |
| Edge-agent PyQt6 | Fotogrammi dal monitor | Riconoscimento della vista, guida per pratica, correzioni con salvataggio automatico e ripresa della sessione, operatore che firma acquisizioni e versioni, Excel versionato per pratica completa |

Le [nove viste](adr/0050-vista-gestione-fidi-letta-dal-testo.md) corrispondono a quattro famiglie PEF. La Scheda Privati è un’applicazione separata. Il vocabolario comprende 45 campi, cinque pagine sorgenti e quattro gruppi Excel.

## Motori e misure

CLI e Tkinter eseguono la [pipeline VLM](adr/0004-budget-retry-derivato-dalle-aree.md) sui file. L’[Edge Agent](adr/0041-edge-agent-solo-offline.md) esegue riconoscimento ed estrazione sul desktop offline. Il processo simulato comprende anche applicativi fuori dal catalogo di cattura. [Decisioni e stato](adr/README.md)

Il lavoro sui modelli locali mantiene in parallelo **RapidOCR + LiLT** e il percorso **OCRia-nano-1 + LiLT**. La versione Nano riaddestrata valutata sui campi usa il rilevatore RapidOCR. Per confrontare le catene servono le stesse schermate di controllo e, per ciascun OCR, il LiLT addestrato sulla sua lettura. Il riconoscimento della vista PEF ha una verifica separata, inclusi ritorni e salti. [Confronto dei modelli](ocr-lilt.md) · [Navigazione dell’edge-agent](navigazione-edge.md)
