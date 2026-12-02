# 0040 – Assistente daemon in system tray, notifiche non invasive e resilienza di cattura

**Accettata il 2 dicembre 2026.**

## Contesto

L’operatore lavora in modo continuo dentro il gestionale BPER. Tenere l’Edge Agent aperto a schermo occupa spazio e rischia di rubare il focus da tastiera o coprire il monitor acquisito; viceversa, un blocco schermo (`Win+L`), un prompt UAC o una breve disconnessione VDI fermavano finora definitivamente il worker di cattura dopo 5 errori consecutivi. Inoltre, su Windows un servizio di sistema gira in Session 0 e non può catturare il desktop né mostrare icone nell’area di notifica, e nella scheda **Cattura** era rimasto un selettore «Modalità» privo di alternative reali oltre a BPER.

## Decisione

1. **Daemon di sessione utente in system tray e singola istanza.**
   - Quando l’area di notifica è disponibile (`close_to_tray = true`), la chiusura della finestra (`X`) o il pulsante **Riduci in tray** nell’intestazione nascondono la finestra mantenendo attiva la cattura. La chiusura reale avviene da **Esci** nel menu tray o `Ctrl+Q` (conservando i controlli su esportazioni in corso, bozze pendenti e sessioni non esportate) oppure al termine della sessione Windows (`commitDataRequest` / `aboutToQuit`). Se la tray non è disponibile, la chiusura resta diretta.
   - `SingleInstanceGuard` (`QLockFile` + `QLocalServer` con `UserAccessOption` sul percorso normalizzato della cartella di recupero) risveglia la finestra già attiva al rilancio dell’app invece di bloccare l’avvio con l’errore di lock su `sessions.lock`.
   - L’avvio supporta `--tray`, `--autostart` e le corrispondenti opzioni in `config.ini` (`start_in_tray`, `auto_start_capture`, `close_to_tray`), oltre al toggle opzionale per utente **Avvia all’accesso di Windows** su `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (`win_startup.py`), senza privilegi amministrativi.

2. **Politica notifiche a 3 livelli senza interruzione del flusso.**
   - **Critici** (salvataggio interrotto, autenticazione/chiave API rifiutata, componente `mss` mancante, watchdog esaurito, eccezione imprevista instradata via `QueuedConnection` al posto di `QMessageBox` modali): notifica di sistema critica (ignora lo snooze), badge rosso sulla tray e ripristino della finestra **senza rubare il focus** (`WA_ShowWithoutActivating` + `SW_SHOWNOACTIVATE` + lampeggio taskbar `FlashWindowEx`). I messaggi inviati all’Action Center di Windows sono sanitizzati e non espongono eccezioni grezze o segreti.
   - **Warning importanti** (conflitto NDG/numero pratica, finestra BPER non inquadrata, copia storica degradata, 3 estrazioni fallite consecutive, schermo indisponibile per ≥ 30 s, riavvio automatico del worker, errore avvio automatico): sola notifica cliccabile (rispetta lo snooze di 30 min e il cooldown per codice) + badge ambra, **senza aprire la finestra**. Il clic sulla notifica apre in primo piano la scheda pertinente (**Coda** per `extraction_failures`, **Cattura** per gli altri).
   - **Eventi normali**: silenziosi in background (aggiornano solo tooltip e riga di stato del menu tray), eccetto l’avviso una tantum alla prima riduzione in tray.

3. **Resilienza in background e rimozione del campo «Modalità».**
   - Su errori transitori di acquisizione schermo (`BPERCaptureWorker._grab_raw()`), il worker non chiama più `stop()`: esegue backoff esponenziale con esponente limitato (1 s → 15 s), ricrea il contesto `mss` dal secondo errore consecutivo, segnala lo stato `waiting_screen` sulla tray, avvisa dopo 30 s e riprende silenziosamente al ritorno del monitor.
   - `CaptureTab` avvia un watchdog che riavvia automaticamente il worker in caso di uscita imprevista (fino a 3 tentativi, con azzeramento del contatore dopo 60 s di funzionamento regolare) e rimuove il selettore «Modalità», operando sempre in modalità BPER.

## Verifica

- [Tray, notifiche a 3 livelli, apertura no-focus, snooze, chiusura e autostart](../../tests/test_tray_alerts.py)
- [Helper Win32 no-focus, avvio automatico `HKCU`, istanza singola e opzioni CLI](../../tests/test_daemon_services.py)
- [Resilienza backoff/ripristino, avvisi router/conflitto/estrazioni, watchdog e GUI solo BPER](../../tests/test_capture_resilience.py)
- [Finestra principale, chiusura con dati non esportati e cattura reale](../../tests/test_main_window.py)

Il 2 dicembre 2026 su Modal (`tools/modal_tests.py`, Qt offscreen): **118 test superati su 118** (10,62 s) sugli 11 moduli tray/daemon/resilienza/UI (`test_tray_alerts.py`, `test_daemon_services.py`, `test_capture_resilience.py`, `test_main_window.py`, `test_capture_tab.py`, `test_base_capture_worker.py`, `test_error_report.py`, `test_win_effects.py`, `test_ui_screenshots.py`, `test_icons.py`, `test_theme.py`), e **1.557 passati** sulla suite veloce completa. Restano da verificare dal vivo su Windows desktop il rendering nativo delle notifiche Action Center, il lampeggio taskbar e il comportamento al blocco schermo `Win+L`.
