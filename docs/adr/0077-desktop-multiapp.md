# 0077 — Desktop multiapplicativi, separazione degli usi e addestramento della testa

**Accettata il 2026-12-17 · Aggiornata il 2026-12-17**  
Consolida 0068 e 0069 accettate. Sostituisce la separazione fisica delle raccolte. Inventario e trainer implementati. Nessun aggiornamento implicito dei pesi di [0071](0071-la-testa-decide-lo-scatto.md).

## Problema e contratto

Uno split originario può indicare addestramento anche per un’immagine riservata alla robustezza. Le vecchie annotazioni non dimostrano retroattivamente visibilità di testo e tooltip. Il [manifest](../../data/desktop-multiapp/manifest.jsonl) governa ID, `file`, origine e uso di 4.905 PNG. [Tracciabilità](../../data/desktop-multiapp/tracciabilita.csv) conserva le chiavi precedenti.

| Popolazione | Uso ammesso |
|---|---|
| Piano nativo, 122 pratiche `schermo-*` | Solo le 3.905 righe con `ammesso_trainer=true` in `examples.jsonl`. Fit 2.301, validazione 832, test interno 772 (split `controllo`). |
| Ex `mutui-desktop`, 48 chiavi della guida | 600 per consultazione e 200 per controllo congelato. Nessuna entra nell’ingresso del trainer. |
| Ex `genai-desktop-v1` e serie v2 | 100 + 100 per `test_robustezza` dopo il congelamento. Le 46 pratiche PEF del primo lotto sono già note all’emulatore. Nessun fit, selezione, calibrazione, riferimento dei vicini, misura di fase o verità OCR. |

Quattro immagini di regressione restano nelle fixture. Il lotto 02 delle prove storiche sulla testa è una popolazione diversa dalla serie v2. Le raccolte precedenti non vanno sommate di nuovo all’inventario.

### Estensione del 17 dicembre

Le 216 aggiunte sono riservate al fit. Per ciascuno dei nove step PEF sono disponibili 18 esempi semplici in più. La nota espansa aggiunge altre 18 schermate. I 36 esempi dei programmi di supporto e dei distrattori esercitano l’astensione della testa PEF. Tutti usano pratiche già assegnate al training. Il test interno, il confronto di robustezza e la validazione mantengono le stesse immagini. Conservare l’impronta delle proiezioni usate per ogni candidato.

Con i pesi delle candidate già fissati, la [prova del 17 dicembre](../riconoscimento-schermo-intero.md#prova-desktop-multiapp-del-17-dicembre-2026) ha usato il controllo interno di 772 immagini. Per valutare modifiche successive serve un nuovo lotto indipendente.

La successiva estensione PEF aggiunge 26 pratiche sintetiche alle 96 iniziali e 320 immagini alle 3.165 righe di quella prova. Entra soltanto nel fit. Le prime 256 coprono i testi del Tipo in Elenco, le righe 3–4 dei soggetti e i fidi con garanzie in ordine variabile. Le ultime 64 completano i confronti per configurazione e stato della beta. Per i casi bloccati all'elenco soggetti la generazione si ferma a p4. Le metriche ottenute prima dell’estensione restano riferite al manifest precedente. Per LiLT occorrono ancora allineamento e verifica dei campi sul corpus nativo.

### Finestre piccole

Prima dell’estensione, la pagina più piccola fra le acquisizioni attese occupava il 45,2% del monitor nel fit e il 48,5% in validazione. Queste percentuali misurano il rettangolo annotato. La testa decide invece in base alla quota di patch che attribuisce al processo. Sul [lotto della prova 0078](0078-verifica-cattura-pef.md) l’abbassamento della soglia recupera otto delle quindici finestre piccole. Sulle altre sette prevale la classe PEF fuori catalogo. Il [riscontro per fotogramma](../../models/pef-beta/compact/diagnosis.json) fissa la diagnosi prima dell’addestramento.

Le 420 immagini aggiuntive sono renderizzate in Chromium a dimensione nativa. Ogni classe riceve 60 esempi di addestramento e 10 di validazione. I negativi comprendono anche pratiche tagliate o coperte, altre viste PEF e applicazioni come Word e Q-Task. Il piano estende la validazione per misurare le finestre piccole senza ricavare soglie da un test. Le 3.485 righe precedenti conservano la stessa impronta. Il comando `--extend-planned` accetta solo i nuovi ID assegnati dal piano e impedisce di trasferire una pratica fra partizioni. L’opzione `--extend-fit` continua a rifiutare i lotti misti.

Il [trainer dedicato](../../tools/train_pef_patch.py) usa il backbone congelato e lo stesso campione di patch per tre inizializzazioni. Per ciascuna usa la regola di calibrazione del trainer ordinario. La validazione confronta le decisioni dopo il controllo dei bordi e della scheda. Hanno priorità, in ordine, meno regressioni puntuali rispetto alla testa distribuita, meno scatti impropri o incompleti, meno mancate acquisizioni sui formati obbligatori, meno mancate acquisizioni totali. A parità prevale il primo seme. La selezione produce un artefatto separato. Per la sostituzione nel client valgono tutti i controlli della decisione 0078.

## Invarianti del trainer

1. Separare per pratica anche secondari e portafogli. Verificare chiavi, NDG, nominativi, numeri e impronte. L’ente CONSAP comune è intenzionale. Fra i [366 esercizi](0075-catalogo-mutui.md) e il piano ci sono 96 sovrapposizioni di numeri e NDG con soggetti diversi. Usare chiavi complete, escludere i casi sovrapposti da importazioni e ripetere il confronto sui volumi completi prima di unire raccolte.
2. Il trainer riceve il monitor intero. Identità, testo DOM, geometrie e stati del [grafo](0073-grafo-mutui-e-desktop.md) sono annotazioni. Classe e zona obiettivo riguardano il catalogo PEF. Escludere le parti occluse dai bersagli e limitare senza rimpiazzo le patch a due volte la classe più rara prima della ponderazione.
3. `embed` salta per default il test. Il fit rifiuta `--control` per questo dataset. Scegliere modello e soglie in validazione. `check` legge il controllo a candidato fissato. `measure` seleziona solo robustezza. Il solo split del manifest includerebbe anche immagini di consultazione.

## Provenienza e limiti

Per produzione di immagini con servizi esterni usare solo riferimenti sintetici `sim-*` di addestramento. Esclusi dati reali, archivio, test, registrazioni ed export con riferimento. Congelare parametri, seme, modello, impronte, classe attesa e geometria. Scartare output difformi, senza rietichettarli. Separare per pratica o blocco di seme e scartare quasi duplicati (distanza pHash ≤ 4).

B inserisce PEF nativa 1:1 in una cornice generata. A rielabora PEF e richiede controllo delle etichette, testo inaffidabile e fase nulla. C riproduce il terminale 5250, D altri applicativi e distrattori. Per leggere campi servono [pixel nativi](0044-corpus-emulatore-hd.md), anche per un futuro terminale. Le eccezioni del lotto 01 restano circoscritte alla sua provenienza. Grafica condivisa e indisponibilità di alcuni volumi remoti limitano la prova di indipendenza.

[Dataset e audit](../../data/desktop-multiapp/README.md) · [Generazione](../schermate-sintetiche/prompt-nano-banana.md) · [Trainer](../../tools/train_screen_head.py) · [Test dati](../../tests/test_desktop_multiapp.py) · [Test fit](../../tests/test_train_screen_head.py)
