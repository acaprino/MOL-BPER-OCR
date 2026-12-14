# EA-14 e EA-16 · Confronto tra OCRia-nano e RapidOCR sulle note BPER

13 dicembre 2026 · Confronto su `baa0eec` · [Verifica su `d6cd4cd`](#verifica-del-client-con-doppia-lettura) · [Registro EA-14](problemi-edge-agent.md#ea-14) · [Registro EA-16](problemi-edge-agent.md#ea-16)

**Raccomandazione.** Mantenere OCRia-nano e verificare la lettura delle righe sui pixel originali. Nel [confronto con i margini adattati](#prova-esplorativa-con-rilevamento-comune) questa variante ha ottenuto 191 note esatte su 290, ignorando gli spazi. La sequenza delle cifre differisce in una schermata, contro 13 di Small con un pixel di margine e 39 di Medium senza margine. Queste 290 schermate ripetono 14 pratiche sintetiche.

**Sostituzione diretta.** L’Edge Agent usa già RapidOCR per localizzare le righe con PP-OCRv6 Small. Sui ritagli del client, il riconoscitore Small di RapidOCR riproduce 97 note su 211 contro le 72 di Nano, spazi esclusi. Le schermate con cifre diverse, incluse due senza ritagli, salgono da 21 a 53. Medium ne sbaglia 113. Per entrambi i modelli abbiamo provato anche i [ritagli gestiti da RapidOCR](#rapidocr-su-pagina-intera) e [margini diversi](#margini-e-finestre-larghe).

**Rischio di partenza.** Su 211 schermate di controllo con nota interamente visibile, il lettore di `baa0eec` restituisce 18 campi vuoti e 4 campi compilati con cifre errate. La [doppia lettura](adr/0064-doppia-lettura-nota.md) ha intercettato i due errori numerici della prova sperimentale. Prima di consegnare un Excel verificare ancora l’intera nota sul testo originale.

## Controllo a 1912 × 1012

Il [riscontro storico](https://modal.com/apps/alfio-caprino/main/ap-8Qr2cprBEWWBtXgCFPljSl) riproduce 20/29 con il lettore di `65cbff4`. Il totale comprende 15 campi correttamente vuoti su «Note a Istruttoria» e 5 note corrette su 14 secondo `training.evaluation.classify_value`. Con il lettore di `baa0eec` le note corrette secondo quel criterio salgono a 7/14. Il criterio normalizza maiuscole e spazi attorno alla punteggiatura e conserva i confini tra parole.

Il [confronto dei caratteri](https://modal.com/apps/alfio-caprino/main/ap-zjuSEBjgNJTW2BpF7cC0pC) usa 173 ritagli di 14 pratiche e 9.985 caratteri di riferimento, di cui 994 cifre. Qui e nelle tabelle seguenti una **nota esatta** coincide con il testo atteso eliminando solo spazi, tabulazioni e a capo. Accenti, maiuscole e punteggiatura contano. Ogni differenza di cifre si conta una volta per nota, anche se cambia più di una cifra.

| Sorgente | Lettore | Note esatte su 14 | Modifiche di caratteri | Note con cifre diverse |
|---|---|---:|---:|---:|
| Preparata | OCRia-nano | 10 | 11 | 1 |
| Preparata | RapidOCR Small | 5 | 26 | 1 |
| Preparata | RapidOCR Medium | 0 | 1.709 | 12 |
| Originale, stessi riquadri | OCRia-nano | 10 | 11 | 0 |
| Originale, stessi riquadri | RapidOCR Small | 3 | 37 | 4 |
| Originale, stessi riquadri | RapidOCR Medium | 0 | 1.710 | 12 |
| Originale, ritaglio di RapidOCR | RapidOCR Small | 8 | 506 | 4 |
| Originale, ritaglio di RapidOCR | RapidOCR Medium | 9 | 561 | 2 |

Con il trattamento del client sia Nano sia Small perdono cifre nella stessa nota. A Nano manca una cifra, a Small due. Su quella nota con gli stessi riquadri riportati sull’originale entrambi recuperano le cifre. Nano presenta ancora differenze nel testo.

### Perché distinguere i ritagli

Nella [prova col motore RapidOCR completo](https://modal.com/apps/alfio-caprino/main/ap-48d06zBEcc90wSvui4cYD0) il lettore Medium riproduce 9 note anche se il numero complessivo di caratteri errati resta alto. La configurazione A4 con PP-OCRv5 Latin Mobile, provata solo a questa dimensione, riproduce 2 note su 14 e sbaglia la sequenza di cifre in 2.

La [prova sulle righe lunghe](https://modal.com/apps/alfio-caprino/main/ap-EPmSHezm4ZvBFKpAQBluRK) ha isolato 52 righe su 173 con larghezza superiore a 21 volte l’altezza. Su queste righe Nano produce 6.006 caratteri senza spazi, Small 5.994 e Medium 4.381. Dividendo le righe larghe negli spazi visibili fra parole, le modifiche necessarie a Medium sulle 14 note scendono da 1.709 a 1.018. Nessuna nota diventa esatta con Medium. Anche passando una sola riga intera alla volta a Medium le note esatte restano zero. Si tratta di una prova diagnostica sulla sensibilità al ritaglio.

## Stessi ritagli su 211 schermate

Il [controllo](https://modal.com/apps/alfio-caprino/main/ap-zjuSEBjgNJTW2BpF7cC0pC) e le [altre 197 schermate](https://modal.com/apps/alfio-caprino/main/ap-JyHSCheU2QKfP8oBkEFUsF) sommano 2.441 riquadri, 145.877 caratteri attesi senza spazi e 14.615 cifre. Le 211 schermate ripetono 14 pratiche sintetiche in finestre diverse. Ogni nota contiene cifre. I tempi riguardano le 209 schermate con almeno un ritaglio.

| Pixel delle righe | Lettore | Esatte | Con spazi | Errori caratteri | Cifre diverse | Segni diversi | Mediana per nota |
|---|---|---:|---:|---:|---:|---:|---:|
| Preparati | Nano | 72 | 56 | 5,04% | 21 | 55 | 47 ms |
| Preparati | Small | 97 | 24 | 5,71% | 53 | 62 | 418 ms |
| Preparati | Medium | 56 | 14 | 17,60% | 113 | 116 | 1.636 ms |
| Originali | Nano | **130** | **118** | **4,89%** | **20** | **42** | 49 ms |
| Originali | Small | 94 | 23 | 5,80% | 49 | 70 | 399 ms |
| Originali | Medium | 41 | 20 | 18,29% | 125 | 141 | 1.645 ms |

- **Con spazi** conta le note identiche dopo aver ridotto ogni sequenza di spazi e a capo a uno spazio e tolto gli spazi esterni. **Errori caratteri** è la somma delle distanze di Levenshtein divisa per il totale dei caratteri attesi, spazi esclusi.
- **Cifre diverse** e **segni diversi** contano le schermate in cui cambia la rispettiva sequenza, inclusi i valori mancanti. I segni comprendono punteggiatura e simboli. In due schermate a 3840 × 2025 mancano tutti i ritagli della nota per tutti i lettori. Una sequenza corretta non certifica la posizione di un separatore o il numero a cui appartiene.
- **Note recuperate e regressioni.** Sui pixel preparati Small recupera 63 testi che Nano sbaglia e ne peggiora 38. Nessuna delle 21 sequenze di cifre errate con Nano diventa corretta con Small. Altre 32 peggiorano. Con Nano sui pixel originali diventano esatti 69 testi e ne peggiorano 11. Una sequenza numerica viene recuperata e nessuna prima corretta peggiora.

### Il campo finale del lettore attuale

Con [OCRia-nano e LiLT](ocr-lilt.md) su immagini preparate, 72 campi su 211 coincidono con l’originale ignorando gli spazi. In 18 schermate il campo resta vuoto. Le 193 letture presenti coincidono tutte con il testo delle righe OCR a spazi rimossi. In 4 letture di tre pratiche cambiano le cifre. In 37 cambiano segni o punteggiatura. I due gruppi possono sovrapporsi. I [dettagli delle quattro finestre](problemi-edge-agent.md#cifre-nel-campo-restituito) separano le cifre errate dalle note assenti.

Sulle 185 schermate larghe meno di 2800 pixel Nano con le righe originali passa da 71 a 128 testi esatti e da 271 a 105 modifiche di caratteri. Tutte le sequenze di cifre coincidono in questa variante. Nelle altre 26 schermate passa da 1 a 2 testi esatti e rimangono 20 sequenze di cifre diverse. Il numero di pixel distingue le fasce di prova e non garantisce il risultato in una nuova finestra.

## RapidOCR su pagina intera

Per controllare quanto incida il ritaglio del client abbiamo provato anche le configurazioni complete [A0 e A1](../src/training/ocr_runner.py) con il profilo `pc4` sulla [finestra di controllo](https://modal.com/apps/alfio-caprino/main/ap-48d06zBEcc90wSvui4cYD0) e sulle [altre dimensioni](https://modal.com/apps/alfio-caprino/main/ap-lyJ7VyfdTE2Pgsz1EMmHKm). In questa prova RapidOCR riceve il PNG originale, rileva le righe e gestisce i propri ritagli, l’orientamento e la soglia del testo. Abbiamo poi selezionato il corpo e ordinato i riquadri con lo stesso criterio usato sopra. Il confronto include differenze di rilevamento, ritaglio e riconoscimento.

| Configurazione | Esatte su 211 | Con spazi | Errori caratteri | Cifre diverse | Segni diversi |
|---|---:|---:|---:|---:|---:|
| A0 · PP-OCRv6 Small | 66 | 15 | 13,42% | 86 | 113 |
| A1 · PP-OCRv6 Medium | 86 | 51 | 15,02% | 87 | 113 |

Medium riproduce più note intere di Small ma totalizza più differenze di caratteri. In entrambe le configurazioni due schermate a 3840 × 2025 non danno alcun testo nel corpo.

## Margini e finestre larghe

Nel [confronto dei margini](https://modal.com/apps/alfio-caprino/main/ap-qn4rSoO42mqXUGDhtqo8ur) a 1912 × 1012 abbiamo variato solo i pixel aggiunti a ogni lato delle stesse 173 righe sul fotogramma preparato. La ripetizione con due pixel riproduce i risultati iniziali. Con gli stessi pesi il margine più efficace cambia da lettore a lettore.

| Margine per lato | Nano | Small | Medium |
|---|---:|---:|---:|
| 0 px | 3 · 0 | 10 · 0 | 9 · 2 |
| 1 px | 8 · 0 | 11 · 0 | 3 · 5 |
| 2 px | 10 · 1 | 5 · 1 | 0 · 12 |

Ogni coppia riporta **note esatte · note con cifre diverse** su 14. Small con un pixel ha 11 note esatte senza spazi. Conservando gli spazi ne restano 2. Il margine di due pixel usato nel client penalizza in particolare Medium.

### Prova esplorativa con rilevamento comune

Dopo la [diagnosi sulle finestre larghe](problemi-edge-agent.md#ea-16) abbiamo eseguito una [seconda misura](https://modal.com/apps/alfio-caprino/main/ap-rFOXqHqkCacQjBGOqeN8Ut). Per tutti i lettori abbiamo tenuto il lato massimo di RapidOCR a 2000 pixel sotto i 2800 pixel di larghezza della pagina nativa e usato 4096 pixel dai 2800 pixel in su. La scelta nasce da queste prove. La soglia rimane sperimentale.

Abbiamo verificato le cinque combinazioni a 1912 × 1012 prima di ripetere le altre dimensioni. Abbiamo poi misurato anche le 79 schermate casuali con nota completa di `emulator-shapes-control-random-v1`. Sono altre dimensioni delle stesse pratiche di controllo. Le 14 schermate di riferimento ripetute non si sommano alle 79. I punteggi riguardano il testo all’interno del pannello individuato sulla pagina. La prova non garantisce che il client possa identificare la pratica o accettare il pannello.

| Lettore e margine | Esatte su 211 | Cifre diverse su 211 | Esatte su 79 | Cifre diverse su 79 | Con spazi su 290 | Segni diversi su 290 | Errori caratteri su 290 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nano su immagine preparata · 2 px | 79 | 1 | 30 | 0 | 85 | 55 | 0,220% |
| Nano su immagine originale · 2 px | **143** | **0** | **48** | 1 | **171** | 37 | **0,094%** |
| Small · 0 px | 116 | 19 | 27 | 15 | 32 | 44 | 0,245% |
| Small · 1 px | 118 | 10 | 31 | 3 | 35 | 45 | 0,209% |
| Medium · 0 px | 141 | 26 | 30 | 13 | 51 | 49 | 0,946% |

Il rilevatore ha trovato 3.511 riquadri nelle 290 schermate, con 200.989 caratteri attesi senza spazi e 20.092 cifre. Small e Medium ricevono i pixel preparati. Cambiando solo i pixel letti da Nano, si recuperano 102 testi e 20 prima esatti peggiorano. I segni differiscono ancora in 37 schermate con i pixel originali.

**Due casi da conservare.** A 1912 × 1012 manca una cifra con Nano sul fotogramma preparato. A 2845 × 1966 nella prova aggiuntiva la sequenza ha una cifra in più con Nano sull’originale. Le due letture di Nano restituiscono entrambe la sequenza attesa nelle altre 288 schermate. Segnalare le divergenze all’operatore avrebbe intercettato entrambi i casi osservati. L’accordo fra le due letture può lasciare passare errori comuni, per esempio una riga persa dal rilevatore, e non controlla il separatore decimale.

**Limiti.** I margini e il trattamento delle finestre larghe sono stati scelti sul gruppo di controllo. La prova non misura nuove pratiche, le altre viste o il pacchetto Windows. Prima di cambiare il client occorre verificare l’identità della pratica, la correttezza dei campi, i tempi, la memoria e l’export anche nelle altre viste. Le prove lasciano aperti EA-14 e EA-16.

## Verifica del client con doppia lettura

**Controllo a 1912 × 1012.** Nella [prova su `d6cd4cd`](https://modal.com/apps/alfio-caprino/main/ap-WPwdCRwQJoVzczFkT6XqGu) il lettore ha restituito 13 delle 14 note complete, tutte con le cifre giuste. Dieci testi coincidono a spazi rimossi. Il caso con una cifra persa nell’immagine preparata è rimasto da verificare. Da qui siamo passati alle altre dimensioni.

**Risultato su 290 schermate di 14 pratiche sintetiche.** Il lettore ha restituito 277 note e ne ha fermate 13. Le 18.983 cifre restituite coincidono tutte con il riferimento. Anche i gruppi numerici estratti con la regola del client coincidono, inclusi segni e separatori riconosciuti dalla regola. Restano **89 testi diversi** ignorando gli spazi, di cui 30 con differenze nella sequenza dei simboli o della punteggiatura. Una doppia lettura concorde non certifica il testo.

| Campione | Complete | Restituite | Da verificare | Esatte senza spazi | Esatte con spazi | Restituite con cifre errate |
|---|---:|---:|---:|---:|---:|---:|
| Controllo a 1912 × 1012, già incluso nella riga seguente | 14 | 13 | 1 | 10 | 10 | 0 |
| `emulator-shapes-v2` | 211 | 201 | 10 | 140 | 126 | 0 |
| `emulator-shapes-control-random-v1` senza controlli ripetuti | 79 | 76 | 3 | 48 | 42 | 0 |
| **Totale** | **290** | **277** | **13** | **188** | **168** | **0** |

**Perché 13 blocchi.** In due casi divergono le cifre, a 1912 × 1012 e a 2845 × 1966. In altri undici le cifre coincidono ma cambiano i segni o i separatori dei numeri. Se avessimo sempre accettato il testo sui pixel originali avremmo pubblicato tre note con gruppi numerici diversi dal riferimento, una delle quali con una cifra in più. Il blocco ha richiesto un altro scatto anche per dieci note con gruppi numerici corretti sull’originale. Tre di queste coincidevano interamente a spazi rimossi. La verifica manuale del testo rimane necessaria.

**Finestre larghe.** Sulle 26 schermate di almeno 2800 pixel di `emulator-shapes-v2`, i 18 campi vuoti sono stati recuperati. Tutte le 26 note hanno le cifre attese e 15 sono esatte a spazi rimossi. A 3840 × 2025 si leggono 173 righe e 14 note, 9 esatte. Nell’altro lotto, la finestra a 2845 × 1966 ha prodotto l’unico blocco della fascia larga.

### Forme e dimensioni delle finestre

Le righe per forma, larghezza e rapporto tra larghezza e altezza raggruppano le stesse 290 schermate in tre modi. Le dimensioni si riferiscono al PNG nativo. Il tempo è la mediana della chiamata a `extract_from_image` su Modal con quattro CPU, esclusi il caricamento iniziale e il recupero del fotogramma.

| Forma | Complete | Restituite | Da verificare | Esatte senza spazi | Tempo in ms |
|---|---:|---:|---:|---:|---:|
| control | 14 | 13 | 1 | 10 | 2898 |
| max-1280x1024 | 14 | 14 | 0 | 12 | 3491 |
| max-1366x768 | 6 | 6 | 0 | 4 | 3002 |
| max-1600x900 | 13 | 13 | 0 | 11 | 3141 |
| max-1920x1080 | 14 | 13 | 1 | 10 | 2876 |
| max-1920x1200 | 14 | 12 | 2 | 9 | 2874 |
| max-2560x1440 | 14 | 14 | 0 | 10 | 2344 |
| max-3840x2160 | 14 | 14 | 0 | 9 | 3140 |
| win-1280x720 | 13 | 12 | 1 | 8 | 2818 |
| win-1700x1050 | 14 | 13 | 1 | 9 | 2747 |
| zoom-90 | 14 | 11 | 3 | 7 | 2487 |
| zoom-110 | 14 | 14 | 0 | 10 | 2974 |
| dpi-125 | 13 | 13 | 0 | 7 | 3461 |
| Casuali v2 | 40 | 39 | 1 | 24 | 2682 |
| Casuali aggiuntive | 79 | 76 | 3 | 48 | 2798 |

| Fascia | Complete | Restituite | Da verificare | Esatte senza spazi | Tempo in ms |
|---|---:|---:|---:|---:|---:|
| Larghezza sotto 1400 px | 50 | 48 | 2 | 36 | 2986 |
| 1400–1999 px | 133 | 123 | 10 | 89 | 2943 |
| 2000–2799 px | 48 | 48 | 0 | 30 | 2509 |
| Da 2800 px | 59 | 58 | 1 | 33 | 3031 |
| Rapporto sotto 1,6 | 57 | 54 | 3 | 38 | 2873 |
| Rapporto 1,6–1,9 | 104 | 99 | 5 | 70 | 2856 |
| Rapporto sopra 1,9 | 129 | 124 | 5 | 80 | 2875 |

### Come ripetere la verifica del client

1. Verificare hash e dimensione dei PNG nativi della vista 9, posizione `top`, ruolo `controllo`. Partire dal controllo v2 e aggiungere le altre forme, poi le finestre casuali del secondo lotto. Tenere separati i 22 scatti privi di voce e i 18 parziali. Il lotto di test resta chiuso.
2. Usare [la preparazione della vista 9](../tools/modal_shape_extraction.py) con `keep_note_source=True`. Eseguire `encode_pixels`, `pack_pending` e `unpack_pending`, poi la copia e la serializzazione usata per il passaggio fra processi. Leggere il fotogramma con il rilevatore, OCRia-nano e LiLT locali. Verificare dopo ogni scatto che il limite del rilevatore sia tornato al valore iniziale.
3. Contare i casi con `_note_digit_conflict` e verificare che manchino sia il valore sia la provenienza del campo. Per gli altri confrontare testo, cifre e gruppi numerici con il DOM. Nella colonna «con spazi» ridurre ogni sequenza di spazi o a capo a uno spazio. Le colonne delle note esatte contano solo testi restituiti.
4. Verificare il numero PEF separatamente dal testo della nota. Sulle **290 schermate complete il numero coincide in tutti i casi**. Per 171 vale il numero ricavato dalle chiavi `sim-…` e `demo` secondo [la generazione delle pratiche](../bper-emulator/bper_synthetic_db.py). Il 14 dicembre abbiamo trascritto manualmente i numeri delle [altre sei pratiche sintetiche](https://modal.com/apps/alfio-caprino/main/ap-nzBhFWoIILJRMuaJ1LIuzJ) dalle schede attive dell’emulatore. Abbiamo confrontato i risultati del lettore con queste trascrizioni prima sulle [sei schermate di controllo](https://modal.com/apps/alfio-caprino/main/ap-VwnOED7VO6Cm61kNDEk7Rw), poi sulle [113 di altre dimensioni](https://modal.com/apps/alfio-caprino/main/ap-PdkKnjzy52qtF6wn8y64LD). Questo riferimento vale per la prova sintetica. Il client richiede ancora l’identità verificata sulla testata PEF.
5. Controllare le esclusioni. I 22 scatti privi di voce sono rimasti vuoti. Dei 18 parziali, 16 sono rimasti vuoti e [due hanno restituito testo senza attribuzione](problemi-edge-agent.md#ea-05).

La [prova del blocco e della riacquisizione fino a Excel](problemi-edge-agent.md#doppia-lettura-nel-client) usa una pratica sintetica. Questi risultati riguardano i sorgenti su Modal. Restano da verificare il pacchetto Windows, le prestazioni sulla postazione e la generalizzazione a pratiche nuove.

## Come ripetere il confronto

1. **Selezione.** Partire da `baa0eec`, [corpus HD versionato](../src/training/README.md) `emulator-shapes-v2`, ruolo `controllo`, vista 9, posizione `top`. Leggere `note_della_richiesta` dal DOM registrato in `valori.csv`. Su 240 schermate di 15 pratiche, 211 hanno esito `TRASCRITTO`, 13 `PARZIALE` e 16 non hanno la voce. Confrontare solo le 211 complete. Verificare hash e dimensione di ogni PNG. Il lotto di test resta chiuso.
2. **Ritagli comuni.** Preparare il fotogramma come [nel client](../src/edge-agent/image_ops.py) con `config.ini` e contrasto attivo. Usare una volta per confronto `PP-OCRv6_det_small.onnx`. Selezionare i riquadri con centro fra la fine della riga dell’autore e il bordo inferiore della nota. Ordinare i centri per y, poi x. Individuare il corpo sull’originale, indipendentemente dal testo riconosciuto. Sul PNG nativo usare il contorno della riga dell’autore e il primo bordo orizzontale sotto il corpo. A zoom 90% e 110% adottare i limiti osservati (sinistra, alto, destra) rispettivamente di (341, 399, 1069) e (383, 489, 1272) pixel e cercare il primo bordo inferiore. Queste coordinate valgono solo per i PNG dei due zoom.
3. **Due sorgenti.** Sul fotogramma preparato usare gli estremi interi del riquadro più due pixel per lato. Sull’originale dividere le coordinate per i fattori di scala effettivi, arrotondare al pixel più vicino e aggiungere i due pixel. Resta identico il rilevamento. Cambiano insieme filtri, scala e margine effettivo.
4. **Lettura.** Confrontare il [lettore OCRia-nano](../src/edge-agent/offline_extraction.py) `h-x1.5-w1-s0` e i riconoscitori delle [configurazioni A0 e A1](../src/training/ocr_runner.py) di RapidOCR 3.10.0, con verifica SHA-256 dei pesi. Usare i ritagli della singola nota, senza eliminare righe per punteggio. Nano usa grigio, altezza 32, allargamento 1,5, gruppi fino a 32 e decodifica CTC del client. RapidOCR usa BGR, altezza 48 e gruppi fino a 6. Concatenare in ordine di lettura.
5. **Verifica separata.** Eseguire anche `OfflineExtractionPipeline.extract_from_image` sul fotogramma preparato intero con OCRia-nano e il suo LiLT. Contare le note vuote a parte. Il confronto dei tre riconoscitori non include LiLT, il riconoscimento della pagina, la cattura Windows o Excel. Per una sostituzione nel prodotto verificare gli altri campi con il rispettivo LiLT e ripetere il [collaudo del client](playbook-edge-agent.md#se-cambia-una-lettera-o-una-cifra).

Le prove hanno usato CPU su Modal, quattro thread per lettore, ONNX Runtime 1.32.0. I tempi sono mediane per nota dopo il riscaldamento. L’ordine dei tre lettori ruota fra le schermate. Il cronometro include la preparazione specifica di ciascun lettore e la decodifica. Esclude il caricamento dei modelli, il trattamento comune dell’immagine, il rilevamento delle righe e LiLT.

I [153 test mirati](https://modal.com/apps/alfio-caprino/main/ap-zA7cRZEkIBh06oBEaw8syt) di lettore offline, configurazioni OCR e corpus delle finestre sono passati. Questi test verificano il comportamento del codice. Per l’esattezza delle note valgono le misure sopra.

## Risultati per finestra

Ogni cella indica **note esatte · note con cifre diverse**. Una nota vuota rientra nelle cifre diverse. Nelle tabelle del primo corpus le prime 13 righe usano i pixel effettivi della pagina. Le ultime sette raggruppano le stesse 40 finestre casuali con nota completa prima per larghezza, poi per rapporto larghezza/altezza, come nell’[ADR 0049](adr/0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md). Le due suddivisioni non si sommano.

### Riquadri del client con due pixel di margine

Le prime tre colonne usano i pixel preparati. Le altre tre usano i pixel originali.

| Finestra o fascia | N | Nano | Small | Medium | Nano orig. | Small orig. | Medium orig. |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1912 × 1012 | 14 | 10 · 1 | 5 · 1 | 0 · 12 | 10 · 0 | 3 · 4 | 0 · 12 |
| 1280 × 889 | 14 | 1 · 0 | 13 · 0 | 11 · 1 | 12 · 0 | 10 · 0 | 8 · 3 |
| 1366 × 633 | 6 | 4 · 0 | 4 · 0 | 4 · 0 | 4 · 0 | 5 · 0 | 3 · 0 |
| 1600 × 765 | 13 | 3 · 0 | 7 · 0 | 3 · 0 | 11 · 0 | 11 · 0 | 0 · 3 |
| 1920 × 945 | 14 | 8 · 0 | 8 · 2 | 0 · 12 | 11 · 0 | 6 · 2 | 0 · 13 |
| 1920 × 1065 | 14 | 3 · 0 | 9 · 0 | 0 · 11 | 10 · 0 | 7 · 2 | 0 · 13 |
| 2560 × 1305 | 14 | 5 · 0 | 0 · 7 | 0 · 13 | 10 · 0 | 1 · 5 | 0 · 14 |
| 3840 × 2025 | 14 | 0 · 14 | 0 · 14 | 0 · 14 | 0 · 14 | 0 · 14 | 0 · 14 |
| 1280 × 720 · finestra | 13 | 1 · 0 | 9 · 2 | 10 · 0 | 8 · 0 | 10 · 0 | 6 · 1 |
| 1684 × 955 · finestra | 14 | 5 · 0 | 10 · 1 | 2 · 4 | 9 · 0 | 7 · 1 | 4 · 3 |
| 1920 × 911 · scala 125% | 13 | 6 · 0 | 11 · 0 | 12 · 0 | 7 · 0 | 10 · 0 | 8 · 2 |
| 1920 × 945 · 90% | 14 | 10 · 0 | 1 · 3 | 0 · 12 | 8 · 0 | 2 · 3 | 0 · 14 |
| 1920 × 945 · 110% | 14 | 5 · 0 | 12 · 0 | 10 · 3 | 10 · 0 | 13 · 0 | 8 · 3 |
| Larghezza < 1400 | 5 | 0 · 0 | 5 · 0 | 3 · 0 | 4 · 0 | 4 · 0 | 4 · 0 |
| Larghezza 1400–1999 | 6 | 3 · 0 | 2 · 1 | 1 · 4 | 4 · 0 | 4 · 0 | 0 · 3 |
| Larghezza 2000–2799 | 17 | 7 · 0 | 1 · 10 | 0 · 15 | 10 · 0 | 1 · 7 | 0 · 15 |
| Larghezza ≥ 2800 | 12 | 1 · 6 | 0 · 12 | 0 · 12 | 2 · 6 | 0 · 11 | 0 · 12 |
| Rapporto < 1,6 | 18 | 4 · 0 | 5 · 6 | 2 · 13 | 11 · 0 | 5 · 6 | 3 · 12 |
| Rapporto 1,6–1,9 | 8 | 2 · 2 | 2 · 5 | 1 · 7 | 4 · 2 | 2 · 3 | 1 · 7 |
| Rapporto > 1,9 | 14 | 5 · 4 | 1 · 12 | 1 · 11 | 5 · 4 | 2 · 9 | 0 · 11 |

### Lettore attuale e RapidOCR con ritagli propri

La colonna del client misura il campo finale con LiLT. Le colonne RapidOCR misurano il testo OCR nel corpo della nota. A destra si contano a parte le assenze già incluse nelle cifre diverse del client.

| Finestra o fascia | N | Client | Small | Medium | Vuote client |
|---|---:|---:|---:|---:|---:|
| 1912 × 1012 | 14 | 10 · 1 | 8 · 4 | 9 · 2 | 0 |
| 1280 × 889 | 14 | 1 · 0 | 5 · 7 | 6 · 7 | 0 |
| 1366 × 633 | 6 | 4 · 0 | 2 · 1 | 4 · 0 | 0 |
| 1600 × 765 | 13 | 3 · 0 | 2 · 6 | 5 · 6 | 0 |
| 1920 × 945 | 14 | 8 · 0 | 4 · 5 | 5 · 6 | 0 |
| 1920 × 1065 | 14 | 3 · 0 | 3 · 4 | 6 · 3 | 0 |
| 2560 × 1305 | 14 | 5 · 0 | 2 · 6 | 3 · 7 | 0 |
| 3840 × 2025 | 14 | 0 · 14 | 0 · 14 | 0 · 14 | 14 |
| 1280 × 720 · finestra | 13 | 1 · 0 | 3 · 5 | 4 · 6 | 0 |
| 1684 × 955 · finestra | 14 | 5 · 0 | 5 · 5 | 7 · 5 | 0 |
| 1920 × 911 · scala 125% | 13 | 6 · 0 | 10 · 0 | 10 · 0 | 0 |
| 1920 × 945 · 90% | 14 | 10 · 0 | 8 · 2 | 9 · 3 | 0 |
| 1920 × 945 · 110% | 14 | 5 · 0 | 9 · 3 | 10 · 4 | 0 |
| Larghezza < 1400 | 5 | 0 · 0 | 3 · 1 | 4 · 1 | 0 |
| Larghezza 1400–1999 | 6 | 3 · 0 | 1 · 3 | 2 · 2 | 0 |
| Larghezza 2000–2799 | 17 | 7 · 0 | 1 · 9 | 2 · 10 | 0 |
| Larghezza ≥ 2800 | 12 | 1 · 7 | 0 · 11 | 0 · 11 | 4 |
| Rapporto < 1,6 | 18 | 4 · 0 | 4 · 9 | 5 · 9 | 0 |
| Rapporto 1,6–1,9 | 8 | 2 · 3 | 0 · 3 | 2 · 3 | 1 |
| Rapporto > 1,9 | 14 | 5 · 4 | 1 · 12 | 1 · 12 | 3 |

### Prova esplorativa, margini adattati

Il limite del rilevatore cambia solo per le finestre larghe. I numeri indicano ancora **note esatte · note con cifre diverse**. Nano mantiene il margine di due pixel.

| Finestra o fascia | N | Nano preparata | Nano originale | Small 0 px | Small 1 px | Medium 0 px |
|---|---:|---:|---:|---:|---:|---:|
| 1912 × 1012 | 14 | 10 · 1 | 10 · 0 | 10 · 0 | 11 · 0 | 9 · 2 |
| 1280 × 889 | 14 | 1 · 0 | 12 · 0 | 10 · 0 | 11 · 1 | 13 · 1 |
| 1366 × 633 | 6 | 4 · 0 | 4 · 0 | 5 · 1 | 4 · 0 | 6 · 0 |
| 1600 × 765 | 13 | 3 · 0 | 11 · 0 | 10 · 0 | 10 · 0 | 13 · 0 |
| 1920 × 945 | 14 | 8 · 0 | 11 · 0 | 9 · 0 | 11 · 0 | 8 · 0 |
| 1920 × 1065 | 14 | 3 · 0 | 10 · 0 | 12 · 0 | 12 · 0 | 12 · 1 |
| 2560 × 1305 | 14 | 5 · 0 | 10 · 0 | 1 · 0 | 1 · 3 | 3 · 4 |
| 3840 × 2025 | 14 | 3 · 0 | 9 · 0 | 0 · 4 | 0 · 1 | 5 · 3 |
| 1280 × 720 · finestra | 13 | 1 · 0 | 8 · 0 | 9 · 0 | 11 · 0 | 12 · 0 |
| 1684 × 955 · finestra | 14 | 5 · 0 | 9 · 0 | 8 · 3 | 6 · 2 | 13 · 1 |
| 1920 × 911 · scala 125% | 13 | 6 · 0 | 7 · 0 | 12 · 1 | 12 · 0 | 13 · 0 |
| 1920 × 945 · 90% | 14 | 10 · 0 | 8 · 0 | 8 · 0 | 6 · 0 | 6 · 5 |
| 1920 × 945 · 110% | 14 | 5 · 0 | 10 · 0 | 13 · 0 | 13 · 0 | 13 · 1 |
| Larghezza < 1400 | 5 | 0 · 0 | 4 · 0 | 4 · 0 | 4 · 0 | 4 · 0 |
| Larghezza 1400–1999 | 6 | 3 · 0 | 4 · 0 | 2 · 2 | 2 · 0 | 4 · 0 |
| Larghezza 2000–2799 | 17 | 7 · 0 | 10 · 0 | 3 · 5 | 3 · 2 | 5 · 6 |
| Larghezza ≥ 2800 | 12 | 5 · 0 | 6 · 0 | 0 · 3 | 1 · 1 | 2 · 2 |
| Rapporto < 1,6 | 18 | 4 · 0 | 12 · 0 | 5 · 3 | 5 · 1 | 7 · 4 |
| Rapporto 1,6–1,9 | 8 | 4 · 0 | 6 · 0 | 1 · 2 | 1 · 0 | 3 · 2 |
| Rapporto > 1,9 | 14 | 7 · 0 | 6 · 0 | 3 · 5 | 4 · 2 | 5 · 2 |

### Altre 79 finestre delle stesse pratiche

| Finestra o fascia | N | Nano preparata | Nano originale | Small 0 px | Small 1 px | Medium 0 px |
|---|---:|---:|---:|---:|---:|---:|
| Larghezza < 1400 | 12 | 4 · 0 | 8 · 0 | 11 · 1 | 10 · 0 | 10 · 1 |
| Larghezza 1400–1999 | 17 | 7 · 0 | 12 · 0 | 8 · 1 | 10 · 0 | 11 · 0 |
| Larghezza 2000–2799 | 17 | 6 · 0 | 10 · 0 | 5 · 3 | 6 · 2 | 5 · 6 |
| Larghezza ≥ 2800 | 33 | 13 · 0 | 18 · 1 | 3 · 10 | 5 · 1 | 4 · 6 |
| Rapporto < 1,6 | 25 | 9 · 0 | 14 · 1 | 10 · 5 | 9 · 0 | 11 · 4 |
| Rapporto 1,6–1,9 | 27 | 10 · 0 | 19 · 0 | 10 · 4 | 16 · 1 | 11 · 3 |
| Rapporto > 1,9 | 27 | 11 · 0 | 15 · 0 | 7 · 6 | 6 · 2 | 8 · 6 |
