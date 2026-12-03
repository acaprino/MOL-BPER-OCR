# Architecture Decision Records

Un ADR registra **una** decisione architetturale: il contesto in cui è stata presa, le alternative
scartate e le conseguenze che ci si porta dietro. Serve a rispondere alla domanda che nasce sei mesi
dopo, quando qualcuno guarda una costante e la trova arbitraria: *perché è così?*

## Perché questa cartella esiste

Il codice dice **cosa** fa. I commenti dicono **come**. Nessuno dei due dice quali alternative sono
state misurate e scartate, né quali numeri giustificano una soglia. Quel materiale, se non viene
scritto, si perde: resta la costante, si perde la ragione, e alla prima pulizia qualcuno la
"semplifica" ripristinando il difetto.

Il caso che ha fatto nascere la cartella è esattamente questo. Il router pagina aveva
`crop_roi = (0.0, 0.12, 1.0, 0.30)` e un `CenterCrop(224)`: due valori che sembrano tuning innocuo e
insieme facevano riconoscere 1 pagina su 9 in esercizio. Nessun commento diceva su cosa fossero
tarati, e nessun test lo verificava.

## Convenzioni

- **Un file per decisione**, numerato progressivamente: `NNNN-titolo-in-kebab-case.md`.
- **Lingua italiana** per il corpo, coerente con `docs/`. Identificatori, nomi di file e simboli
  restano in inglese come nel codice.
- **Immutabili una volta accettati.** Un ADR non si riscrive: se la decisione cambia, si scrive un
  ADR nuovo che *supera* il precedente, e sul vecchio si aggiorna solo il campo `Stato` con il
  rimando. La storia delle decisioni vale quanto la decisione corrente.
- **Numeri, non impressioni.** Se una decisione poggia su una misura, la misura va nell'ADR con
  quello che è stato misurato e come. Un ADR che dice "sembrava più robusto" non serve a nessuno.
- **Ogni ADR che cambia comportamento cita il test che lo protegge.** L'ADR spiega il perché, il
  test impedisce la regressione. Senza il test, l'ADR è un desiderio.

## Stati

| Stato | Significato |
|---|---|
| `Proposto` | Scritto, non ancora deciso |
| `Accettato` | In vigore, il codice lo rispetta |
| `Superato da NNNN` | Non più in vigore: la decisione è stata sostituita |
| `Rifiutato` | Valutato e scartato. Si conserva: sapere cosa è stato escluso e perché evita di riproporlo |

## Indice

| # | Titolo | Stato |
|---|---|---|
| [0001](0001-normalizzazione-inquadratura-frame.md) | Normalizzare l'inquadratura del frame sulla finestra applicativa | Accettato |
| [0002](0002-riconoscimento-pagina-roi-e-coseno-centrato.md) | Riconoscimento pagina: ROI sul contenuto e coseno centrato | Accettato |
| [0003](0003-chiave-cache-prototipi-con-geometria.md) | La chiave della cache prototipi include la geometria di embedding | Accettato |
| [0004](0004-budget-retry-derivato-dalle-aree.md) | Budget di retry derivato dal numero di aree | Accettato |
| [0005](0005-router-ml-invece-di-router-llm.md) | Router pagina ML invece di router LLM | Superato da 0006 |
| [0006](0006-router-llm-come-predefinito.md) | Router LLM come predefinito, ML come ripiego | Superato da 0041 |
| [0007](0007-conferma-stabilita-su-frame-invariato.md) | Confermare la stabilità con un frame invariato | Accettato |
| [0008](0008-classificatore-locale-prototipi-reali-e-classi-di-scarto.md) | Classificatore locale: prototipi da ritagli reali e classi di scarto | Accettato |
| [0009](0009-ritaglio-contenuto-solo-su-inquadratura-calibrata.md) | Il ritaglio del contenuto si applica solo all'inquadratura calibrata | Superato da 0010 |
| [0010](0010-ritaglio-autorizzato-dal-percorso-e-dalla-famiglia.md) | Il ritaglio calibrato: autorizzato dal percorso, limitato alla famiglia | Accettato |
| [0011](0011-prototipi-tooltip-rimandati-purezza-di-popolazione.md) | Prototipi per le pagine tooltip: rimandati finche' la popolazione non e' pura | Accettato |
| [0012](0012-prototipi-interamente-nella-popolazione-live.md) | Prototipi interamente nella popolazione live: la misura che lo 0011 aspettava | Accettato |
| [0013](0013-risultati-nell-ordine-di-acquisizione.md) | Pubblicare i risultati nell'ordine di acquisizione | Accettato |
| [0014](0014-acquisizione-per-visita-con-esito.md) | Acquisire per visita e confermare l'esito dell'estrazione | Accettato |
| [0015](0015-scatto-manuale-nel-thread-di-cattura.md) | Eseguire lo scatto manuale nel thread di cattura | Accettato |
| [0016](0016-adapter-per-famiglia-di-modelli.md) | Un adapter per famiglia di modelli | Accettato |
| [0017](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md) | Identità NDG condivisa tra valutazione e consolidamento | Accettato |
| [0018](0018-appiattimento-soggetti-con-merge-e-provenienza.md) | Appiattire i soggetti con merge e provenienza del vincitore | Accettato |
| [0019](0019-filtro-soggetti-da-retry-su-tabella-vuota.md) | Filtrare i soggetti del retry che riempie una tabella vuota | Accettato |
| [0020](0020-pagina-sorgente-separata-dal-gruppo-export.md) | Separare la pagina sorgente dal gruppo di esportazione | Accettato |
| [0021](0021-dotenv-prima-del-motore-nella-gui-tkinter.md) | Caricare dotenv prima del motore nella GUI Tkinter | Accettato |
| [0022](0022-addestramento-lilt-da-revisione-umana.md) | Addestrare LiLT da valori revisionati e pratiche separate | Accettato |
| [0023](0023-campi-fidi-dalla-prima-riga-della-tabella.md) | Ricostruire i campi Fidi dalla prima riga della tabella | Accettato |
| [0024](0024-ndg-del-fondo-di-garanzia-non-e-identita.md) | L'NDG del Fondo di garanzia non è un'identità | Accettato |
| [0025](0025-righe-dei-soggetti-centrate-e-testata-sulla-riga-ndg.md) | Righe dei soggetti centrate e testata letta dalla sua etichetta | Accettato |
| [0026](0026-celle-fidi-lette-per-colonna.md) | Celle Fidi lette per colonna sotto la testata della tabella | Accettato |
| [0027](0027-ogni-pratica-ha-un-ruolo.md) | Ogni pratica ha un ruolo: addestramento, controllo o test | Accettato |
| [0028](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) | Tabelle Elenco e Soggetti lette per colonna | Accettato |
| [0029](0029-pratica-di-riferimento-nell-archivio.md) | La pratica di riferimento è una pratica dell'archivio come le altre | Accettato |
| [0030](0030-prototipi-delle-pagine-distribuiti-con-l-app.md) | I prototipi delle pagine sono distribuiti con l'app, non calcolati all'avvio | Accettato |
| [0031](0031-modello-dinov2-nel-pacchetto.md) | Il pacchetto contiene il modello DINOv2 | Accettato |
| [0032](0032-data-in-una-sola-radice.md) | `data/` contiene un solo archivio pulito, `data/dataset` | Accettato |
| [0033](0033-correzioni-dell-operatore-e-tema-proprio.md) | Le correzioni dell'operatore vincono sul consolidato, solo in memoria; tema proprio al posto di `qt-material` | Accettato |
| [0034](0034-lightonocr-surya-oxr-rifiutati.md) | Rifiutati LightOnOCR-3, Surya e OXR-1.0 per leggere e dividere le schermate | Rifiutato |
| [0035](0035-ocr-delle-pratiche-di-test-permesso.md) | La lettura OCR delle pratiche di test è permessa | Accettato |
| [0036](0036-screenvlm-rifiutato.md) | Rifiutato ScreenVLM per leggere le schermate | Rifiutato |
| [0037](0037-navigazione-per-pratica.md) | Guidare la navigazione e conservare la copertura delle viste per pratica | Accettato |
| [0038](0038-evidenze-del-router.md) | Riconoscere garanzie e note con riscontri visivi nel router LLM e nel classificatore locale | Accettato |
| [0039](0039-recupero-sessioni.md) | Rendere recuperabili catture, correzioni e decisioni di navigazione | Accettato |
| [0040](0040-daemon-system-tray-e-notifiche.md) | Assistente daemon in system tray, notifiche non invasive e resilienza di cattura | Accettato |
| [0041](0041-edge-agent-solo-offline.md) | Edge-agent sempre e solo offline con OCRia-nano, LiLT e DINOv2 | Accettato |
| [0042](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md) | Inquadratura su finestra attiva senza titolo obbligatorio «BPER» e guardie anti-falsi-positivi | Accettato |
| [0043](0043-stato-pratica-e-blocco-cattura.md) | Localizzare PEF, seguire la pratica nella Mappa e bloccare la cattura in caso di cambio incompatibile | Implementato |
| [0044](0044-corpus-emulatore-hd.md) | Usare solo screenshot HD nativi dell'emulatore nei dataset dei modelli | Accettato |

## Da scrivere

Le scelte già portanti nel codice, elencate in `AGENTS.md` sotto *Architectural Constraints*, non
hanno ancora un ADR. Vanno recuperate a ritroso quando si lavora sulla zona che le riguarda, non
tutte in una volta: un ADR scritto senza ricostruire il contesto reale è peggio di un ADR assente.

Candidati, in ordine di quanto costerebbe scoprirli nel modo sbagliato:

- Pipeline multi-passata anchor → main → retry, e perché l'ordine di post-processing è vincolante
- Prompt come dati in `prompts/*.json`, e l'asimmetria voluta fra fail-fast del catalogo prompt e
  degrado silenzioso del catalogo pagine
- Edge-agent solo locale, senza backend remoto
- Configurazione via variabili d'ambiente lette a import-time, e l'ordine di bootstrap che ne dipende
- Cattura ed estrazione disaccoppiate su un pool di thread daemon
- Output strutturato via Pydantic, con il ripiego a JSON libero sui Gemini recenti (la scelta per
  famiglia è nello [0016](0016-adapter-per-famiglia-di-modelli.md); manca il perché del ripiego)
