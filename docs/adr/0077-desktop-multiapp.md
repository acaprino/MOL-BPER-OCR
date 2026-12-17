# 0077 — Dataset desktop, robustezza e selezione della testa

**Stato** · Accettata  
**Origine** · 17/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0068, 0069

## Motivazione e scelta

L’inventario comprende anche consultazione e controlli. Solo gli esempi ammessi alimentano il trainer. La partizione di allenamento aggiorna i pesi, la validazione sceglie candidato e soglia, il controllo misura il candidato fissato.

## Conseguenze e limiti

Le immagini generate per robustezza restano escluse dalla scelta, dai riferimenti, da OCR e da LiLT. Le directory citate nelle prove precedenti descrivono l’origine dei lotti consolidati.

<a id="adr-0077"></a>

## Un solo dataset desktop-multiapp per la testa DINOv3

### Motivo

Gli usi sperimentali registrati alla fonte erano incompatibili con la destinazione di 100 immagini di robustezza. Alcune pratiche sono già note all’emulatore. Gli 800 monitor del processo conservano split per pratica, ma le annotazioni disponibili non permettono di certificare retroattivamente la visibilità del testo o di tutti i tooltip.

### Decisione

Un solo [manifest](../../data/desktop-multiapp/manifest.jsonl) governa l’inventario, gli ID e l’uso dei 4.165 PNG. Il campo `origine` e la [tracciabilità](../../data/desktop-multiapp/tracciabilita.csv) conservano gli identificativi precedenti. Per tutti gli strumenti i percorsi correnti sono quelli del campo `file`.

Il solo [ingresso del trainer](../../data/desktop-multiapp/examples.jsonl) contiene le 3.165 righe con `ammesso_trainer=true`. La generazione confronta chiavi, NDG, nominativi e numeri con i profili locali. Le pratiche secondarie e i portafogli sono dello stesso split. L’istituzione che garantisce i mutui CONSAP è condivisa intenzionalmente. Le immagini del piano provengono dal rendering dell’emulatore e dei controlli nel browser. Sono esclusi i fotogrammi.

La scelta delle soglie e del candidato usa la validazione. `embed` esclude il controllo per impostazione predefinita. Il fit rifiuta `--control` per questo dataset. `check` legge il test a candidato fissato. I bersagli per patch escludono le parti coperte della finestra obiettivo. Prima della ponderazione, il campionamento limita senza rimpiazzo la classe più numerosa al doppio della più rara.

Le 600 immagini di consultazione, i 200 monitor di robustezza e i 200 di controllo congelato mantengono le proprie impronte e assegnazioni di origine. `measure` seleziona i soli esempi con uso `test_robustezza`. Quattro immagini di regressione restano nelle fixture dei test. La decisione lascia invariati i pesi, il catalogo delle nove viste e la politica del client.

### Estensione del 17 dicembre

Le 216 aggiunte sono riservate al fit. Per ciascuno dei nove step PEF sono disponibili 18 esempi semplici in più. La nota espansa aggiunge altre 18 schermate. I 36 esempi dei programmi di supporto e dei distrattori esercitano l’astensione della testa PEF. Tutti usano pratiche già assegnate al training. Il test interno, il confronto di robustezza e la validazione mantengono le stesse immagini. Conservare l’impronta delle proiezioni usate per ogni candidato.

## Riscontro e limiti

Il [contratto](../../data/desktop-multiapp/README.md) descrive i controlli di pubblicazione e le fonti. I casi restano sintetici anche quando una funzione è documentata nei filmati. Il dominio grafico comune limita l’indipendenza della verifica. L’audit locale non consente di attestare l’assenza di collisioni con file remoti indisponibili. Qualsiasi unione successiva richiede un confronto delle identità e delle impronte sul volume completo. Le annotazioni DOM servono alla localizzazione e alla verifica visiva. I test eseguibili sono in `tests/test_desktop_multiapp.py`.

<a id="adr-0068"></a>

## Corpus separato `genai` per riconoscimento multi-applicativo e distrattori

Il permesso di sperimentare con immagini generate vale per un corpus con provenienza esplicita, separato dal testo di riferimento. Evitare dati personali nei servizi esterni e rigettare immagini con contenuto diverso dal prompt. I [prompt del lotto 01](../schermate-sintetiche/prompt-nano-banana.md) descrivono gli scarti e le tolleranze originali.

<a id="adr-0069"></a>

## Lotto 01 come test di robustezza nel ciclo DINOv3

Il lotto 01 di 100 immagini entra nel controllo di robustezza a candidato fissato. I risultati si rendicontano separatamente dal test nativo perché alcune pratiche sono note e i generatori possono riscrivere il testo. Anche la banca di esempi è esclusa da questi dati.
