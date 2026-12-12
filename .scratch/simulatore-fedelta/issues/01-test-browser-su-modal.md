# 01 — Test browser su modal

**Bloccato da:** nessuno

## Cosa consegna

I test nel browser del simulatore si eseguono su Modal e hanno un esito di partenza scritto.

## Criteri di accettazione

- [x] Un comando esegue tutti i test nel browser su Modal, con il simulatore avviato nel contenitore.
- [x] L'esito di partenza (passati, falliti, motivo dei falliti) è scritto in questo ticket.
- [x] I test che falliscono solo per il carattere di sistema mancante sono elencati a parte.
- [x] Le istruzioni del progetto dicono come si lanciano.

## Esito

Fatto il 28/11/2026. Comando: `python -m modal run tools/modal_browser_tests.py` (con `--args "<file>"` per un file solo).

Esito di partenza: 206 test, 203 passati, 3 falliti.

- `bper_directory.cjs` «a name up to 127 px shows whole…» e `bper_truth_audit.cjs` «the served truth of every state…» (3 violazioni: nome tagliato in due viste, NDG in una): dipendono dal carattere. La verità usa le metriche di Segoe UI misurate su Windows, il contenitore disegna con Selawik. Con il carattere di ripiego le violazioni erano 12. Da confermare con Segoe UI vero.
- `bper_simulator.cjs` «changing dossier keeps the synthetic identity…»: `page.reload` interrotto, intermittente (passava nelle due esecuzioni precedenti).

Corretti strada facendo: due attese di `bper_scheda.cjs` che non potevano passare (aspettavano `body` visibile, ma ha altezza zero); i test delle colonne vogliono il primo insieme di profili e la pratica di riferimento sullo stesso server.

Test Python su Modal: 1483 passati, 22 saltati, 1 fallito (`test_classifier_refuses_prototypes_of_another_embedding_geometry`: nel contenitore il modello DINOv2 non c'è).
