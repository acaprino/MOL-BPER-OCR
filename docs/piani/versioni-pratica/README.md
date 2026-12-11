# Lavoro in corso: export per pratica, versioni e operatore

Cartella di lavoro temporanea. Contiene i documenti che servono a riprendere l'implementazione
in un'altra sessione. Va rimossa a lavoro concluso, quando ADR 0056 e 0057 e la documentazione
stabile descrivono il comportamento.

## Che cosa chiede il titolare

- Ogni pratica PEF esce in un unico Excel completo, con i dati di tutte le sessioni.
- Ogni export ha una versione. Anche le acquisizioni OCR della pratica sono numerate.
- Le modifiche ai dati, l'operatore e lo storico delle versioni sono registrati.
- All'avvio della GUI l'operatore inserisce sempre il proprio nome.

## File

| File | Contenuto |
|---|---|
| `spec.md` | Requisiti del titolare (sezioni A-F), in inglese per gli agenti |
| `decisioni.md` | Decisioni vincolanti sulle domande aperte del progetto; prevalgono su `design.md` |
| `design.md` | Progetto approvato: modello dati, API, atomicità, migrazione, interfaccia, log, ADR |
| `pacchetti.json` | I sei pacchetti di lavoro (WP1-WP6): file, dipendenze, lavoro, test da scrivere prima |
| `handoff.md` | Deviazioni dichiarate dagli implementatori e osservazioni dei revisori di WP1-WP4 |

## Stato all'11/12/2026

| Pacchetto | Stato |
|---|---|
| WP1 archivio e primitive dei frame | Fatto, rivisto, nel commit `e6dadc3` |
| WP2 dominio della pratica | Fatto, rivisto e corretto, nel commit `e6dadc3` |
| WP3 workbook versionato | Fatto, rivisto, nel commit `e6dadc3` |
| WP4 client (`local_extraction_client.py`) | Implementato, **non ancora rivisto**; nel commit WIP successivo |
| WP5 Dati estratti, export e Storico versioni | Da fare |
| WP6 avvio e operatore, finestra, guida, CLI d'emergenza, ADR 0056-0057, documentazione | Da fare |
| Revisione d'integrazione e scenari end-to-end | Da fare |

Test noti come rossi finché WP5 e WP6 non sono fatti:

- `tests/test_workbook_export_coverage.py` si blocca su un `QMessageBox.critical`, perché
  `ui/workbook_export.py` (WP5) chiama ancora l'export per sessione sulle pratiche PEF.
- `tests/test_recovery_export.py`: 2 test falliscono con «La sessione contiene solo pratiche PEF»,
  perché `recovery_export.py` (WP6) chiama ancora l'export per sessione.
- `tests/test_gui_config.py` fallisce solo in ambienti senza `tkinter`.

Nota di processo su WP4: l'implementatore dichiara di aver scritto i test insieme al codice e di aver
registrato la prova rossa a posteriori contro il client di HEAD. Il test pianificato
`test_migration_takes_a_snapshot_first` manca, anche se il codice crea la copia storica prima della
migrazione. La revisione di WP4 deve controllarlo.
