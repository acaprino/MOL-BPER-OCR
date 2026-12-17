# 0041 — Distribuzione offline e confine con i client VLM

**Stato** · Accettata  
**Origine** · 02/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0040, 0045

## Motivazione e scelta

Il desktop deve lavorare senza credenziali o rete. Il pacchetto contiene il backbone DINOv3 verificato, le teste, OCRia-nano e il LiLT abbinato. La CLI batch e la GUI Tkinter conservano la selezione del provider. Il launcher che apre il desktop rispetta il confine offline.

## Conseguenze e limiti

L’avvio Windows resta da verificare sullo ZIP esatto. Un test sui sorgenti Linux lascia aperti preflight, tema, area di notifica, permessi e modelli inclusi.

<a id="adr-0041"></a>

## Eseguire routing ed estrazione sul desktop senza servizi remoti

La cattura dello schermo bancario deve funzionare su una postazione isolata. La selezione del provider resta disponibile nella CLI batch e nella GUI Tkinter. L’edge-agent PyQt6 usa esclusivamente modelli locali, anche quando viene avviato con `main.py --gui`.

### Confine operativo

| Componente | Responsabilità sul desktop |
|---|---|
| `MLPageRouter` | Riconosce la vista. Nella versione di riferimento `33c88e6` usa DINOv2 con i prototipi distribuiti. |
| `OfflineExtractionPipeline` | Il detector PP-OCRv6 individua le righe. OCRia-nano legge i ritagli con ONNX Runtime. LiLT assegna i ruoli alle parole, che il decoder ricompone nei campi canonici. |
| Preflight e pacchetto | La build include modelli, prototipi e cache del backbone. Prima della cattura il preflight controlla gli asset locali e segnala quelli mancanti o danneggiati. |
| Configurazione | `router = ml` è imposto anche con vecchi INI. Le modalità remote e l’upload HTTP sono disabilitati. Il pacchetto viene distribuito senza credenziali API. |

Il caricamento differito dei moduli condivisi consente al desktop di usare schema e normalizzatori senza inizializzare LangChain. Un ripiego remoto in caso di modello mancante invierebbe schermate fuori dalla postazione proprio quando l’operatore si aspetta elaborazione locale. [Bootstrap](../../src/edge-agent/bootstrap.py) · [Estrazione](../../src/edge-agent/offline_extraction.py) · [Modelli e packaging](0002-riconoscimento-pagina-roi-e-coseno-centrato.md#adr-0031)

### Motivo della scelta del lettore

Sul controllo storico di 146 campi, OCRia-nano con il suo checkpoint LiLT ha ottenuto **142/146** campi esatti, con circa **0,52 s** per lettura su quattro core CPU. Sullo stesso controllo i percorsi RapidOCR A0 e A1 raggiungevano rispettivamente il 93,2% e il 95,2%. Sul test storico da video il candidato promosso ha ottenuto 491/544. Questi risultati spiegano la scelta del checkpoint del 2 dicembre 2026. Per i candidati successivi vale il corpus HD. [Checkpoint e risultati per popolazione](../../models/README.md) · [Protocollo HD](0044-corpus-emulatore-hd.md)

### Verifica

La suite copre avvio con vecchie configurazioni, asset mancanti, assenza di chiamate remote e catena di estrazione locale. [Modalità offline](../../tests/test_offline_only_mode.py) · [Detector, lettore e LiLT](../../tests/test_offline_extraction.py)

<a id="adr-0040"></a>

## Assistente daemon in system tray, notifiche non invasive e resilienza di cattura

1. **Daemon di sessione utente in system tray e singola istanza.**
   - Quando l’area di notifica è disponibile (`close_to_tray = true`), la chiusura della finestra (`X`) o il pulsante **Riduci in tray** nell’intestazione nascondono la finestra mantenendo attiva la cattura. La chiusura reale avviene da **Esci** nel menu tray o `Ctrl+Q` (conservando i controlli su esportazioni in corso, bozze pendenti e sessioni non esportate) oppure al termine della sessione Windows (`commitDataRequest` / `aboutToQuit`). Se la tray non è disponibile, la chiusura resta diretta.
   - `SingleInstanceGuard` (`QLockFile` + `QLocalServer` con `UserAccessOption` sul percorso normalizzato della cartella di recupero) risveglia la finestra già attiva al rilancio dell’app invece di bloccare l’avvio con l’errore di lock su `sessions.lock`.
   - L’avvio supporta `--tray`, `--autostart` e le corrispondenti opzioni in `config.ini` (`start_in_tray`, `auto_start_capture`, `close_to_tray`), oltre al toggle opzionale per utente **Avvia all’accesso di Windows** su `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (`win_startup.py`), senza privilegi amministrativi.

2. **Politica notifiche a 3 livelli senza interruzione del flusso.**
   - **Critici** (salvataggio interrotto, componente `mss` mancante, watchdog esaurito, eccezione imprevista instradata via `QueuedConnection` al posto di `QMessageBox` modali): notifica di sistema critica (ignora lo snooze), badge rosso sulla tray e ripristino della finestra **senza rubare il focus** (`WA_ShowWithoutActivating` + `SW_SHOWNOACTIVATE` + lampeggio taskbar `FlashWindowEx`). I messaggi inviati all’Action Center di Windows sono sanitizzati e non espongono eccezioni grezze o segreti.
   - **Warning importanti** (conflitto NDG/numero pratica, finestra BPER non inquadrata, copia storica degradata, 3 estrazioni fallite consecutive, schermo indisponibile per ≥ 30 s, riavvio automatico del worker, errore avvio automatico): sola notifica cliccabile (rispetta lo snooze di 30 min e il cooldown per codice) + badge ambra, **senza aprire la finestra**. Il clic sulla notifica apre in primo piano la scheda pertinente (**Coda** per `extraction_failures`, **Cattura** per gli altri).
   - **Eventi normali**: silenziosi in background (aggiornano solo tooltip e riga di stato del menu tray), eccetto l’avviso una tantum alla prima riduzione in tray.

3. **Resilienza in background e rimozione del campo «Modalità».**
   - Su errori transitori di acquisizione schermo (`BPERCaptureWorker._grab_raw()`), il worker non chiama più `stop()`: esegue backoff esponenziale con esponente limitato (1 s → 15 s), ricrea il contesto `mss` dal secondo errore consecutivo, segnala lo stato `waiting_screen` sulla tray, avvisa dopo 30 s e riprende silenziosamente al ritorno del monitor.
   - `CaptureTab` avvia un watchdog che riavvia automaticamente il worker in caso di uscita imprevista (fino a 3 tentativi, con azzeramento del contatore dopo 60 s di funzionamento regolare) e rimuove il selettore «Modalità», operando sempre in modalità BPER.

### Verifica

- [Tray, notifiche a 3 livelli, apertura no-focus, snooze, chiusura e autostart](../../tests/test_tray_alerts.py)
- [Helper Win32 no-focus, avvio automatico `HKCU`, istanza singola e opzioni CLI](../../tests/test_daemon_services.py)
- [Resilienza backoff/ripristino, avvisi router/conflitto/estrazioni, watchdog e GUI solo BPER](../../tests/test_capture_resilience.py)
- [Finestra principale, chiusura con dati non esportati e cattura reale](../../tests/test_main_window.py)

Il 2 dicembre 2026 su Modal (`tools/modal_tests.py`, Qt offscreen): **118 test superati su 118** (10,62 s) sugli 11 moduli tray/daemon/resilienza/UI (`test_tray_alerts.py`, `test_daemon_services.py`, `test_capture_resilience.py`, `test_main_window.py`, `test_capture_tab.py`, `test_base_capture_worker.py`, `test_error_report.py`, `test_win_effects.py`, `test_ui_screenshots.py`, `test_icons.py`, `test_theme.py`), e **1.557 passati** sulla suite veloce completa. Restano da verificare dal vivo su Windows desktop il rendering nativo delle notifiche Action Center, il lampeggio taskbar e il comportamento al blocco schermo `Win+L`.

<a id="adr-0045"></a>

## Applicare il tema Qt prima del preflight

Il tema Qt precede il preflight. Avvisi e finestre di errore devono essere leggibili anche se la configurazione impedisce di raggiungere la finestra principale.
