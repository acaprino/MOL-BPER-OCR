# 0062 — Separare la configurazione della postazione dal lavoro sulla pratica

- Data 2026-12-13
- Stato accettato

## Contesto

L’operatore sceglie quale sessione aprire e quali dati verificare. La frequenza e il titolo
della finestra dipendono dalla postazione. La GUI li ricopiava nella configurazione a ogni
avvio della cattura e limitava la frequenza a 10 fotogrammi al secondo.

## Decisione

L’edge-agent passa al worker la configurazione letta da `config.ini`. I campi `fps` e
`window_title_contains` restano a carico di chi configura la postazione. L’estrazione
continua a funzionare in locale come previsto dall’[ADR 0041](0041-edge-agent-solo-offline.md).

In **Cattura** la guida indica il passo successivo. Lo scatto manuale compare durante la
cattura se il catalogo offre pagine selezionabili. Il registro conserva i dettagli tecnici.
Quando manca l’inquadratura, il riepilogo segnala la sospensione della cattura automatica
e indica come riportare PEF in primo piano.

In **Dati estratti**, **Vai al campo** e le intestazioni di gruppo seguono le cinque pagine
di origine, compresa la Scheda Privati. L’Excel conserva i quattro gruppi di esportazione,
l’ordine dei 45 campi e le etichette scelte dall’operatore. La ricerca filtra la vista.
NDG, denominazione e numero pratica restano fissi mentre si scorrono i campi.
L’operatore vede chi firma e quale pratica sta esportando. Restano valide le regole
per le [pratiche incomplete](0058-nessun-export-parziale.md).

## Verifica

- `tests/test_capture_tab.py` verifica i controlli disponibili, i parametri all’avvio e gli avvisi.
- `tests/test_capture_navigation_ui.py` copre le istruzioni lunghe e le azioni sulle viste.
- `tests/test_data_table_tab.py` copre il filtro e la selezione di un campo rinominato sulla stessa pratica.
- `tests/test_main_window.py` verifica la ripresa della sessione e la scorciatoia di esportazione.
