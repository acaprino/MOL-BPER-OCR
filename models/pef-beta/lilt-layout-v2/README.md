# LiLT per PEF · candidato P2 del 18 dicembre 2026

**Esito della validazione locale.** Il candidato recupera 12 valori su pagine native, mantiene tutti i valori già corretti nei tre confronti e lascia invariato il risultato del client su Gestione Fidi. Il [classificatore](classifier.safetensors) è separato dai pesi attivi. Per autorizzare il passaggio al client restano la prova indipendente e il collaudo sul dispositivo Windows.

| Prova | Pagine | Prima, P1 | Candidato P2 | Persi |
|---|---:|---:|---:|---:|
| Pagine PEF native, 8 pratiche | 125 | 932/949 | **944/949** | 0 |
| Gestione Fidi con filtri e verifiche del client | 37 | 356/361 | **356/361** | 0 |
| Validazione del corpus precedente | 48 | 375/380 | **376/380** | 0 |

Le 37 pagine di Gestione Fidi sono comprese nelle 125. Le colonne contano singoli valori visibili, anche quando si ripetono in finestre diverse. I risultati dei tre gruppi vanno letti separatamente. Nel [riscontro per campo](validation.json) si trovano i gruppi `val`, `prep` e `legacy`, le differenze per finestra e gli identificativi delle pagine con scostamenti.

## Che cosa cambia per l’operatore

- **Elenco.** Si recuperano la data di creazione di `pef-1025` con scala 1,25 e due letture della denominazione di `pef-1031` che inglobavano IM o M. Nei sette elenchi APP la fase rimane vuota. Sul gruppo precedente migliora la denominazione di `val-probe-06-p2`.
- **Nota.** A 2560 × 1440 la nota aperta di `pef-1028` torna completa senza la parola Fase.
- **Garanzia.** Le otto letture recuperate della dicitura breve `457 - CONSAP DR BIS` riguardano **una sola pratica** in otto configurazioni. Nei PNG nativi il ruolo permette di recuperare il testo. Con i filtri del client due letture del ruolo rimangono errate prima dei controlli. Il client verifica il testo originale del popup, la descrizione breve e la posizione del numero di fido. Restituisce sei descrizioni verificate, come in P1. A 1912 × 1012 al 90% e a 2560 × 1440 al 100% lascia due celle vuote perché manca il collegamento. Il numero della pratica e F1 rimangono corretti in 37 casi su 37.

Il cliente vedrebbe ancora tre errori OCR nelle pagine di Gestione Fidi filtrate, due nella descrizione al 90% e uno nel tipo operazione a 2560 × 1440. Sui PNG nativi i cinque scostamenti residui riguardano il badge B assente tre volte al 90%, il tooltip BMB e la denominazione del primo soggetto a 2560 × 1440. In tutti e cinque i casi il testo OCR non si allinea esattamente all’annotazione.

## Confronti per finestra

Nelle cinque configurazioni principali si confrontano gli stessi 124 valori di 16 viste. I conteggi per larghezza includono anche le finestre aggiuntive, con combinazioni di pagine diverse.

| Configurazione | P1 | P2 |
|---|---:|---:|
| 1912 × 1012 al 100% | 123/124 | 124/124 |
| 2560 × 1440 al 100% | 120/124 | 122/124 |
| 2880 × 1620 al 100% | 123/124 | 124/124 |
| 1912 × 1012 al 90% | 120/124 | 121/124 |
| 1912 × 1012 al 110% | 123/124 | 124/124 |

| Larghezza del PNG | P1 | P2 |
|---|---:|---:|
| 1400–1999 px | 537/547 | 544/547 |
| 2000–2799 px | 183/188 | 186/188 |
| 2800–3499 px | 140/141 | 141/141 |
| Almeno 3500 px | 6/6 | 6/6 |
| Meno di 1400 px | 66/67 | 67/67 |

La validazione copre 19 configurazioni. I sei valori sopra i 3500 pixel sono troppo pochi per concludere che qualsiasi finestra di queste dimensioni sia coperta.

## Addestramento e scelta

Il [corpus nativo](../../../data/pef-beta/lilt-layout-v2/README.md) fornisce 1.211 immagini ammesse di 24 pratiche, 35 configurazioni e 13 combinazioni di tipo, stato e fase. Delle 298.019 parole OCR, 2.262 hanno etichetta `IGNORE`. Il programma esclude anche 272 parole senza annotazione positiva che il modello di base assegna alla denominazione con probabilità superiore al 99%. Un nome parzialmente visibile può essere escluso dal valore atteso pur restando leggibile. Usarlo come esempio negativo aveva causato errori sull’NDG. Restano 295.485 parole per l’ottimizzazione.

L’encoder LiLT è congelato. Si aggiornano soltanto cinque delle 37 righe del classificatore, per creazione, denominazione, evidenze, nota e garanzia CONSAP DR BIS. Per la sola garanzia si aggiungono otto pagine p7 ammesse del [precedente gruppo di addestramento](../../../data/pef-beta/lilt/train/manifest.jsonl), con 56 parole positive per la forma lunga. Si mantengono le stesse parole, coordinate e dimensioni usate dal lettore. Le etichette del simulatore servono per l’addestramento e la misura.

La prima prova con tutte e cinque le righe ha perso sette campi nativi. La seconda ha recuperato dodici campi nativi ma ha perso due campi nel client e due nel gruppo precedente. Entrambe sono state scartate. Il nuovo confronto abbina il ripasso della forma lunga al controllo sulle parole estranee al popup. La tabella `trials` registra le undici varianti dell’ultima prova. Una perdita anche su un solo campo, una fase inventata, una nuova risposta errata o un valore aggiuntivo non verificato impediscono la selezione. Fra le varianti ammesse si sceglie quella con più recuperi nativi.

Queste verifiche hanno guidato la scelta. Le 561 immagini di otto pratiche del test indipendente restano riservate. Le prove misurano il lettore di campi su PEF. La cattura del monitor, il passaggio fra schermate, il consolidamento e l’Excel sul desktop remoto Windows richiedono un collaudo separato.

## Riproduzione

Dalla radice del progetto usare l’ambiente Python di addestramento con PyTorch CPU, Transformers e safetensors. I pesi di base e gli archivi OCR devono essere disponibili in locale. Scegliere una destinazione nuova e una cartella di lavoro esterna al repository per la cache. Il programma registra versioni, parametri e impronte nel riscontro.

```bash
python tools/train_pef_lilt_head.py --cache ../work/pef-p2-cache --out ../work/pef-p2-candidato
```

Per ripetere una prova in memoria, caricare il modello di base e passare a `load_head` il file del candidato, l’impronta SHA-256 di `models/lilt/model.safetensors` e i ruoli nello stesso ordine di `models/lilt/labelmap.json`. Applicare i due tensori soltanto a `model.classifier` nel processo di prova. Il file contiene il classificatore completo, senza encoder. Il salvataggio del modello distribuito rimane escluso.

## Verifica dei pesi salvati

Ricaricando il classificatore dal file, l’inferenza diretta con `training.model.predict` conferma ruoli e probabilità alle sei cifre decimali del lettore per tutte le 47.203 parole dei tre confronti. La sezione `direct_inference` del [riscontro](client-smoke.json) distingue i 125 ingressi nativi, le 37 ripetizioni filtrate e i 48 ingressi del corpus precedente.

La ripetizione dai PNG usa il filtro predefinito e il metodo `OfflineExtractionPipeline.extract_from_image` su Linux. OCR e LiLT comunicano fra due ambienti Python locali. Sette immagini di validazione riproducono gli esiti previsti. Nei [cinque casi aggiuntivi](../../../data/pef-beta/lilt-layout-v2/robustness/manifest.jsonl) sono corretti F2, F3 e F10 sulla prima riga. Con E o pulsante vuoto il numero richiede verifica. Rapporto e importo rimangono quelli della prima linea anche se la seconda riporta F1. Questi cinque casi sintetici sono esclusi da addestramento e selezione.

L’ultima esecuzione locale di `python -m pytest tests -q` ha registrato 3.378 test superati, 39 saltati e 9 avvisi. Due timeout della prima esecuzione sotto carico non si sono ripresentati eseguendo la suite con risorse CPU dedicate. Le soglie dei test sono rimaste invariate.
