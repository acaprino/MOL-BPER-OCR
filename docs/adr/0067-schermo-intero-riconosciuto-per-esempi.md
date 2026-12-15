# 0067 — Riconoscere lo schermo intero con DINOv3, per esempi

- **Stato:** Proposto
- **Data della proposta:** 2026-12-15
- **Integra:** [0066](0066-applicativo-pagina-e-fase-letti-dal-testo.md), che resta la fonte di vista e fase, e [0065](0065-vista-elenco-letta-dal-testo.md#indipendenza-dal-contenitore)
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)

## Contesto

Requisito del proprietario, 15 dicembre 2026: il riconoscimento di applicativo e pagina deve girare solo su CPU ed essere molto veloce, e il modello a immagini va usato meglio di come lo usa il router.

Il router usa DINOv3 in due tempi. Un localizzatore cerca nella finestra il rettangolo della pagina; poi una testa lineare, addestrata solo su pagine senza cornice, legge il ritaglio. Gli errori misurati nella 0065 nascono nel primo tempo: un rettangolo che include un pannello o taglia la pagina. Il primo tempo costa anche più del secondo: 1,2 s per trovare la finestra contro 0,16 s per leggerla, su 4 core.

La 0066 legge applicativo, pagina e fase dal testo. Il testo arriva solo con l'OCR, circa 1,1 s a schermo: va bene allo scatto, non per guardare ogni fotogramma.

## Decisione

1. **Lo schermo intero in una passata.** Il fotogramma della finestra, con tutto ciò che il programma ospite disegna attorno alla pagina, entra in DINOv3 ViT-S/16 largo 512 px con le sue proporzioni, l'altezza arrotondata a patch interi. Si usa il vettore di classe (`DINOv3PageClassifier.embed_screen`). Nessun ritaglio prima.
2. **La risposta viene dagli esempi più vicini.** Un file di esempi (`screen-references.json` accanto agli altri riferimenti del router) tiene un vettore per ogni schermata d'esempio, con l'applicativo e la pagina che mostra, oppure nessuno dei due per un programma fuori dal processo. Lo schermo prende l'identità più frequente fra i 5 esempi più simili; a parità vince quella con gli esempi più simili (`screen_recognizer.py`).
3. **Aggiungere un applicativo è aggiungere esempi.** `tools/build_screen_references.py` legge una cartella di schermate, una sottocartella per applicativo e pagina con gli identificativi del catalogo del processo e `_altro` per i programmi estranei, e scrive il file. Non addestra nulla: calcola un vettore per schermata sulla CPU. Rifiuta una cartella che non nomina un applicativo o una pagina del catalogo e un'identità con meno di 3 esempi, che non potrebbe mai vincere fra 5.
4. **Gli esempi estranei servono.** Senza esempi di altri programmi ogni schermo somiglierebbe a una pagina del processo. Con una testa lineare al posto degli esempi vicini gli schermi estranei presi per PEF sono stati 26 su 230, con gli esempi vicini 5, e nessuno quando gli esempi comprendono pagine in cornici diverse.
5. **Per ora il client osserva.** Quando il router cerca la finestra in un fotogramma cambiato, il client chiede anche che cosa mostra lo schermo intero e lo scrive nel log (`screen_monitor.shows`) accanto alla pagina trovata dal localizzatore. Nessuno scatto cambia. Senza il file di esempi, o con un file danneggiato o calcolato con un altro modello o un'altra larghezza, il router lavora come prima e il log lo dice.
6. **Il testo resta la fonte di vista e fase** (0050, 0065, 0066) e della pagina di uno scatto automatico. L'immagine non distingue le viste della stessa pagina: 635 giuste su 975.

7. **Il file di esempi della prova è nel pacchetto, in sola osservazione.** Scelta del proprietario, 15 dicembre 2026: `src/edge-agent/assets/templates/bper/screen-references.json` tiene gli 826 esempi descritti in «Verifica». Il file contiene solo vettori, nessuna immagine. Le 670 pagine PEF vengono dall'emulatore; le 156 schermate estranee vengono da fuori, perché l'emulatore non le produce: è un'eccezione alla regola sui dataset ([0044](0044-corpus-emulatore-hd.md)), ammessa finché la risposta è solo scritta nel log. Prima che la risposta decida uno scatto, gli esempi vanno scelti e misurati di nuovo (vedi «Passi successivi»).

## Alternative scartate

- **LiLT per riconoscere la schermata.** Provato il modello di base con una testa sopra, sugli stessi schermi: 429 giusti su 463 contro i 449 di DINOv3, e 1,3 s a schermo perché serve l'OCR. Sulle schermate reali ha letto «Note» come «Gestione Fidi» 20 volte su 144 e ha preso per PEF 9 schermate di terminale su 40. Non è stato riaddestrato per intero: serve una GPU.
- **Una testa lineare sullo schermo intero.** Giusta sulle pagine in cornice (975 su 975), ma prende per PEF un programma mai visto. E ogni applicativo nuovo vorrebbe un addestramento.
- **Una testa per patch** che dia insieme pagina e posizione. La pagina è giusta in 969 su 975, il riquadro è buono solo in 792, peggio con cornici chiare.
- **Correggere il localizzatore cornice per cornice.** Scartata già nella 0066.

## Verifica

Tutto eseguito il 15 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo.

- **Esempi:** 826 schermate. 670 pagine PEF dell'emulatore (pratiche da sim-010 a sim-015): dentro Chrome vero a schermo intero, massimizzato e no, chiaro e scuro, e dentro cornici disegnate a caso. 156 schermate estranee: siti in Chrome, programmi Windows della raccolta pubblica ScreenSpot (licenza Apache 2.0), un terminale.
- **Prova:** 1.438 schermi mai visti, con il codice di questa decisione dalla cartella di schermate alla risposta del classificatore.

| Gruppo | Schermi | Giusti | Estranei presi per PEF | PEF non riconosciute |
|---|---|---|---|---|
| PEF in cornici disegnate mai viste (altre pratiche e misure) | 975 | 975 | | 0 |
| PEF in Chrome (altre pratiche, anche 1366 e 2560 px) | 49 | 47 | | 0 |
| PEF reali, schermate della banca | 144 | 142 | | 2 |
| Altri siti in Chrome (siti mai visti) | 72 | 72 | 0 | |
| Schermate in stile AS/400 in un terminale | 40 | 40 | 0 | |
| Terminale con altro dentro | 9 | 9 | 0 | |
| Programmi Windows | 66 | 66 | 0 | |
| Programmi macOS (sistema mai visto) | 78 | 78 | 0 | |
| Scheda Privati reale (applicativo mai visto) | 5 | 5 | 0 | |
| **Totale** | **1.438** | **1.434** | **0** | **2** |

- **Tempo:** 114 ms di mediana a schermo, ridimensionamento compreso. Il file di esempi si costruisce in 115 s.
- **Confronto con LiLT e con la testa lineare:** su 463 di questi schermi, con 290 esempi; i numeri sono sopra.
- **Test:** `tests/test_shipped_screen_references.py` (il file nel pacchetto si legge con la geometria del router, nomina solo pagine del catalogo o programmi estranei, ogni identità ha abbastanza esempi), `tests/test_screen_recognizer.py` (voto, parità, file danneggiato), `tests/test_build_screen_references.py` (cartelle, rifiuti), `tests/test_dinov3_router.py` (una sola passata alle proporzioni dello schermo, esempi assenti o danneggiati), `tests/test_bper_capture_framing.py` (la riga di log, lo scatto invariato).

## Limiti noti

- Le schermate AS/400 della prova sono testo scritto da noi in un terminale, non un vero AS/400. Come «estranee» sono riconosciute; come applicativo del processo servono schermate vere.
- Chrome è quello di prova su Linux con un gestore di finestre semplice, non Chrome su Windows 11. Le 144 schermate reali vengono da una postazione della banca.
- Le pagine PEF fuori catalogo (Home, Note a Istruttoria) non hanno esempi: non sono state misurate.
- Non è stata fatta la misura per forma e fascia di dimensione sui lotti sigillati, né il collaudo del pacchetto Windows.
- La posizione della pagina nella finestra resta al localizzatore.
- Gli esempi nel pacchetto non comprendono schermate AS/400 né macOS: nella prova erano fra gli schermi mai visti, riconosciuti come estranei.
- Quando il localizzatore lavora, il client fa una passata in più sullo schermo intero: 114 ms di mediana nel contenitore di prova, non misurati sulla postazione di collaudo.

## Passi successivi

1. **Scegliere gli esempi definitivi.** Il file nel pacchetto è quello della prova. Prima che la risposta decida uno scatto servono esempi catturati sulle postazioni vere (Chrome su Windows, i programmi che l'operatore usa accanto alla PEF) e una decisione del proprietario su fonte e licenza degli esempi estranei.
2. **Far decidere lo scatto alla risposta sullo schermo intero** al posto del localizzatore, dopo aver letto il log su postazioni vere e fatto la misura per forma.
3. **Il programma dal sistema operativo** (processo e titolo), che la 0066 lascia aperto.
4. **Un vero secondo applicativo** con le sue schermate.
