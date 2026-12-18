# MutuiOnline BPER · Estrazione delle pratiche di credito

Il data entrista individua la pratica in Nuova PEF, apre soggetti, fidi, garanzie e note e raccoglie i dati della Scheda Privati. L’edge-agent segue le viste sul monitor e riunisce i valori in una riga Excel per pratica. Il tracciato comprende **45 campi**. La guida mostra dove leggerli e come recuperare una vista saltata. [Guida al data entry](docs/guida-pef.md)

## Dove iniziare

| Devo… | Riferimento |
|---|---|
| Capire il sistema attuale e le decisioni aperte | [Indice degli ADR](docs/adr/README.md) · [Client offline](docs/adr/0041-edge-agent-solo-offline.md) · [Processo e simulazione](docs/adr/0073-grafo-mutui-e-desktop.md) |
| Seguire una pratica avanti e indietro e sapere cosa manca | [Passi dell’operatore](docs/guida-pef.md) · [Navigazione dell’edge-agent](docs/navigazione-edge.md) |
| Acquisire una pratica in PEF e controllare i dati prima dell’Excel | [Manuale utente](docs/manuale-utente.md) · [Disposizione delle finestre](docs/manuale-utente.md#21-buone-pratiche-per-la-cattura-in-pef) · [Due fidi nella stessa pratica](docs/manuale-utente.md#due-fidi-nella-stessa-pratica) |
| Risolvere l’avviso «Nota · verifica cifre e segni» | [Doppia lettura e nuovo scatto](docs/manuale-utente.md#doppia-lettura-della-nota) · [Prove con l’emulatore](docs/confronto-ocr-note.md#verifica-del-client-con-doppia-lettura) |
| Riprendere il lavoro dopo un arresto o recuperare un backup | [Recupero ed esportazione delle sessioni](docs/recupero-sessioni.md) |
| Mantenere RapidOCR + LiLT e OCRia-nano-1 di LlamaIndex + LiLT | [Stato dei due percorsi, risultati e ciclo di aggiornamento](docs/ocr-lilt.md) · [Comandi di training](src/training/README.md) |
| Esaminare i desktop sintetici per DINOv3 | [Atlante](data/desktop-multiapp/indice.html) · [Copertura e audit](data/desktop-multiapp/README.md#copertura-e-audit) · [Contratto](data/desktop-multiapp/README.md) |
| Addestrare e misurare i modelli su screenshot HD | [Corpus dell’emulatore e comandi](src/training/README.md) · [Confronti per forma](models/README.md#confronti-storici-dei-router) |
| Installare e usare l’app | [Avvio](docs/07-getting-started.md) · [Configurazione](docs/10-configuration-guide.md) |
| Segnalare un problema di Edge Agent o verificare una correzione | [Registro dei problemi](docs/problemi-edge-agent.md) · [Playbook di diagnosi e collaudo](docs/playbook-edge-agent.md) |
| Riprodurre una sessione con pratiche sintetiche | [Simulatore](bper-emulator/README.md) · [Confronto con la registrazione PEF](docs/registrazione-pef-2026-11-26.md) · [Prove di cattura e replay](bper-emulator/live_test_README.md) |
| Modificare o integrare il motore | [Architettura](docs/04-architecture.md) · [API Python](docs/12-python-api.md) · [Indice completo](docs/INDEX.md) |

## Eseguire l’applicazione

Su Windows, `run_edge_agent.bat` avvia la GUI con Python 3.12 o 3.13. I comandi si eseguono dalla radice del repository.

| Comando | Risultato |
|---|---|
| `python src/edge-agent/edge_agent.py` | Cattura dal monitor, guida e correzioni nella tabella **Dati estratti**, export Excel |
| `python main.py` | Estrazione e confronto della pratica di riferimento con i valori di `data/dataset/valori.csv` |
| `python gui_app.py` | Estrazione da file selezionati con GUI Tkinter, con valutazione facoltativa |
| `python bper-emulator/serve_bper_simulator.py` | Simulatore web locale per esercitarsi su dati sintetici |

L’edge-agent riconosce le viste con DINOv3 ViT-S/16 ed estrae i campi offline con OCRia-nano e LiLT. Per avviarlo da sorgente, prepara una volta i pesi con `python tools/bundle_dinov3.py --download models/dinov3`. La CLI e l'app Tkinter usano il VLM OpenAI o Gemini configurato nel file locale `.env`. [Modelli e provenienza](models/README.md)

## Chiavi API e cronologia Git

- **2026-07-21**: una chiave OpenAI committata in `src/edge-agent/config.ini` è stata **rimossa dall'intera cronologia git** (`git filter-repo` + force-push). Tutti gli hash dei commit sono cambiati. **Chi ha clonato prima di quella data deve ri-clonare**: un push o merge da un clone vecchio reintrodurrebbe la chiave nella cronologia.
- Per CLI e Tkinter, imposta `LLM_API_KEY` nel file `.env` escluso da Git. L'edge-agent avvia i modelli locali con `router = ml`. [Modalità offline](docs/adr/0041-edge-agent-solo-offline.md)
