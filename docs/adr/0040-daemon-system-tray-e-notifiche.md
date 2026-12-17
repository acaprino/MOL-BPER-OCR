# 0040 — Applicazione residente nella sessione dell’operatore

**Accettata il 2026-12-02 · Aggiornata il 2026-12-17**  
Integra 0045 e 0062, accettate. Implementata in PyQt6.

## Contesto e scelta

L’operatore lavora in PEF e deve conservare il focus della tastiera. Un servizio Windows in Session 0 non ha accesso al desktop interattivo. L’agente gira nella sessione utente. `SingleInstanceGuard` associa `QLockFile` e `QLocalServer` privato al percorso normalizzato del recupero. Una seconda apertura richiama l’istanza attiva. Il lock dell’archivio protegge anche gli accessi fuori dalla GUI.

`theme.py` applica palette, icone e stile Qt prima del preflight senza importare `ui.main_window` e il motore. Sostituire `qt-material` mantenendo widget e segnali evita una riscrittura QML. Acrylic introdurrebbe trasparenze nel monitor acquisito.

La configurazione della postazione resta nell’INI. La GUI passa al worker frequenza, filtro titolo e monitor (valori iniziali 3 fps, filtro vuoto, monitor 1) senza riscriverli né imporre il precedente tetto di 10 fps. La modalità è BPER.

## Comportamento e conseguenze

- Con tray disponibile e `close_to_tray`, chiudere la finestra mantiene la cattura. Esci, Ctrl+Q o fine sessione terminano il processo. L’uscita interattiva protegge esportazioni, bozze e lavoro non esportato. Senza tray la chiusura è diretta. Avvio nascosto e avvio cattura sono scelte distinte (`--tray`, `--autostart`). Registrazione facoltativa in HKCU per il singolo utente.
- In Cattura la guida propone il passo utile e, in presenza di scelte, lo scatto manuale. Dati estratti segue le cinque pagine sorgenti con ricerca e colonne identificative fisse. L’[Excel](0058-nessun-export-parziale.md) conserva quattro gruppi. Operatore e pratica devono essere identificabili prima della firma.
- Eventi ordinari aggiornano lo stato. Gli avvisi importanti hanno badge ambra, intervallo per codice, sospensione di 30 minuti e accesso alla scheda pertinente. Gli eventi critici ignorano la sospensione, segnalano in rosso e mostrano la finestra senza attivarla. Le notifiche di sistema escludono dettagli di eccezioni e segreti.
- Per blocco schermo, UAC o VDI il worker attende da 1 a 15 secondi con intervalli crescenti, ricrea `mss` dal secondo errore, segnala l’attesa e avvisa dopo 30 secondi. Fermarsi dopo pochi errori lascerebbe la sessione incustodita. Per un’uscita inattesa `CaptureTab` tenta fino a tre riavvii, azzerando il conteggio dopo 60 secondi regolari. Esauriti i tentativi avvisa l’operatore.

## Riscontri e limiti

`src/edge-agent/edge_agent.py`, `theme.py`, `win_startup.py`, `single_instance.py` e `ui/` implementano il ciclo. Le prove Qt fuori schermo non coprono Action Center, lampeggio, blocco e accesso reali su Windows. [Playbook](../playbook-edge-agent.md) · [Tray](../../tests/test_tray_alerts.py) · [Avvio](../../tests/test_daemon_services.py) · [Ripristino](../../tests/test_capture_resilience.py) · [Tema](../../tests/test_theme.py)
