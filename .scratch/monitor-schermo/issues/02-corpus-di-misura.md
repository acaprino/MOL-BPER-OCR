# 02 — Corpus di misura

**Stato:** proposta, da approvare

**Bloccato da:** nessuno

## Cosa consegna

Un insieme di immagini con la verità nota, uguale per tutti i candidati: dove si trova l'applicativo, quale pagina mostra, oppure che non c'è.

## Criteri di accettazione

- [ ] Usa solo pratiche con ruolo di addestramento o controllo; un controllo lo rifiuta se trova una pratica di test.
- [ ] Composizioni con rettangolo noto al pixel: scrivania uniforme, scrivania non uniforme, finestra coperta in parte, finestra in parte fuori dal monitor, finestra dentro un desktop remoto.
- [ ] Finestre ridimensionate prese dal simulatore in Chrome su Modal, ad almeno quattro dimensioni, con la pagina nota per costruzione. Nessuno screenshot scalato.
- [ ] Schermate estranee con etichetta affidabile, oppure la lacuna è scritta con il numero di immagini disponibili.
- [ ] Un manifesto elenca ogni immagine con origine, pagina, rettangolo e ruolo della pratica.
- [ ] Il corpus si ricostruisce con un comando.

## Stato al 02/12/2026

Approvato dal responsabile il 02/12/2026. Prima di costruire ho trovato materiale già presente:

- `tools/make_framing_corpus.py`: composizioni con rettangolo noto al pixel (schermi, scale, sfondi, annidamento). Riusato così com'è.
- `tools/benchmark_backbones.py`: misura di localizzazione su quel corpus. Esteso ai modelli `timm` e lanciato su Modal con `tools/modal_benchmark_framing.py`.
- `tests/fixtures/frames/registry.json`: 2.145 fotogrammi reali con etichetta di pagina o di schermata estranea e rettangolo stimato (non verità al pixel). Avevo scritto che le schermate estranee mancavano: era sbagliato.

Fatto: il primo e il sesto criterio per le composizioni esistenti (solo la pratica di riferimento, ruolo addestramento; un comando).

Fatto il 02/12/2026, seconda parte (`tools/window_corpus.py`, `tools/modal_window_corpus.py`, `bper-emulator/capture_window_sizes.cjs`, `tests/test_window_corpus.py`):

- finestre ridimensionate dal simulatore in Chrome su Modal a 5 dimensioni, pagina nota per costruzione, nessuna schermata scalata: 95 finestre;
- composizioni con rettangolo noto al pixel: scrivania disegnata, scrivania piena, sfondo reale, finestra coperta in parte, finestra in parte fuori dal monitor, finestra dentro un'altra: 190 ricette;
- manifesto (`outputs/window-corpus/manifest.json`): per ogni immagine origine, pagina, dimensione, scena, rettangolo, tipo di rettangolo, ruolo della pratica;
- controllo che rifiuta una pratica di test o senza ruolo, con test scritti prima (falliti, poi 14 passati su Modal);
- ogni scena distribuita su tutte le pagine e le dimensioni (la prima versione dava a ogni pagina sempre le stesse scene: corretto);
- un comando: `modal run tools/modal_window_corpus.py::build`. Il corpus sta in `outputs/`, fuori da git: si ricostruisce.

Schermate estranee, conteggi: fra i fotogrammi rivisti del registro, 15 «altro applicativo» sono usati come sfondo. Gli 8 «vuoto» sono esclusi: più d'uno mostra la PEF sotto un popup, cioè una seconda finestra dell'applicativo. I 68 «BPER fuori processo» non sono usati.

Non fatto:

- la misura del «se c'è» sui fotogrammi reali;
- un rettangolo che comprenda schede e barra del browser: il simulatore non li disegna;
- più di tre pratiche e più di una sessione di sfondi.
