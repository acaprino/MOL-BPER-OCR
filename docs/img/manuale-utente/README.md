# Immagini del manuale utente

Schermate generate in modalità offscreen con soli dati sintetici per [`manuale-utente.md`](../../manuale-utente.md). Nessun dato reale di clienti o pratiche è presente in queste immagini.

| Immagine | Contenuto | Sorgente |
|---|---|---|
| `01-cattura-avvio.png` | Scheda **Cattura** pronta all'avvio (`○ Cattura ferma`, nuova sessione) | Render Qt offscreen (`MainWindow`, tema chiaro) |
| `02-cattura-attiva-guida.png` | Scheda **Cattura** attiva con **Guida alla pratica** e scatto manuale abilitato | Render Qt offscreen (`MainWindow` + `NavigationCard`, dati sintetici) |
| `03-dati-estratti.png` | Scheda **Dati estratti** con 3 colonne bloccate e cella corretta manualmente | Render Qt offscreen (`DataTableTab`, dati sintetici) |
| `04-dati-estratti-bozza.png` | Barra di recupero di una bozza di modifica aperta in **Dati estratti** | Render Qt offscreen (`DataTableTab`, bozza sintetica) |
| `05-coda-elaborazione.png` | Scheda **Coda** con letture in corso, conflitto selezionato e pulsante di esclusione | Render Qt offscreen (`QueueTab`, snapshot sintetico) |
| `06-mappa-processo.png` | Scheda **Mappa** con grafo BPER PEF e cronologia delle visite | Render Qt offscreen (`ProcessMap`, visite sintetiche) |
| `07-cattura-in-pausa.png` | Schermata di protezione **Cattura in pausa** (`Verifica e riprendi` / `Ferma cattura`) | Render Qt offscreen (`CaptureLockOverlay`) |
| `08-tema-scuro.png` | Scheda **Dati estratti** in tema scuro | Render Qt offscreen (`MainWindow`, tema scuro) |
| `09-pef-elenco-sintetico.png` | Nuova PEF 3.0: *Elenco Pratiche* (pratica sintetica `99000001`) | Emulatore `bper-emulator` (`demo__1600x900-native__s1.png`) |
| `10-pef-fidi-sintetico.png` | PEF 2.0: *Gestione Fidi e Garanzie* (pratica sintetica `99000001`) | Emulatore `bper-emulator` (`demo__1600x900-native__s5.png`) |
| `11-operatore.png` | Finestra **EdgeAgent · Operatore** con un nome sintetico (`Mario Rossi`) | Render Qt offscreen (`OperatorDialog`) |
| `12-pratica-non-completa.png` | Finestra **Pratica non completa** della pratica sintetica `99000001` con due viste mancanti | Render Qt offscreen (`WorkbookExport`, archivio sintetico) |
| `13-storico-versioni.png` | **Storico versioni** della pratica sintetica `99000001` con due versioni esportate | Render Qt offscreen (`VersionHistoryDialog`, archivio sintetico) |
| `14-due-fidi-proposti.png` | F2 prima di F1 e due ipoteche collegate a linee diverse | [Esempio sintetico di robustezza](../../../data/pef-beta/lilt-layout-v2/robustness/pef-stress-F2.png) |
| `15-garanzia-consap.png` | Fumetto CONSAP DR BIS con riferimento F1 leggibile nella riga G1 | [Schermata sintetica di validazione](../../../data/pef-beta/lilt-layout-v2/val/pef-1025-LAV-p7-1280x1025-100.png) |
