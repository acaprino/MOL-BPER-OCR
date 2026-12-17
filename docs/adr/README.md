# Decisioni architetturali

L’indice include le decisioni fino alla [0077](0077-desktop-multiapp.md) del 17 dicembre 2026. Le decisioni sul desktop descrivono il software versionato. I risultati sperimentali sono associati al corpus e al candidato misurati. Il [collaudo del pacchetto Windows](../playbook-edge-agent.md#collaudo-del-pacchetto-windows) verifica le funzioni presenti nell’eseguibile distribuito.

| Domanda | Da dove partire |
|---|---|
| Quale motore legge la schermata? | [Desktop offline](0041-edge-agent-solo-offline.md) · [CLI e GUI Tkinter](0004-budget-retry-derivato-dalle-aree.md) |
| Perché un frame viene ignorato o rimane in attesa? | [Ammissione BPER](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md) · [Visita e stabilità](0014-acquisizione-per-visita-con-esito.md) |
| A quale fascicolo finiscono le Note se l’operatore cambia pratica? | [Contesto PEF](0043-stato-pratica-e-blocco-cattura.md) · [Ordine delle catture](0013-risultati-nell-ordine-di-acquisizione.md) |
| Perché una nota visibile può bloccare l’export? | [Visibilità del riquadro](0063-visibilita-nota-della-richiesta.md) · [Doppia lettura di cifre e segni](0064-doppia-lettura-nota.md) |
| Quale Excel di una pratica è quello buono, e chi l’ha prodotto? | [Export per pratica](0056-export-per-pratica-tra-sessioni.md) · [Versioni e operatore](0057-versioni-export-acquisizioni-operatore.md) · [Nessun export parziale](0058-nessun-export-parziale.md) · [Chiudere una lettura da verificare](0059-chiusura-letture-da-verificare.md) · [Operatore mancante e decisioni sigillate](0060-operatore-mancante-e-decisioni-sigillate.md) |
| Cosa si recupera dopo un blocco? | [Processo del lettore](0046-processo-locale-di-estrazione.md) · [Sessione e correzioni](0039-recupero-sessioni.md) |
| Quali immagini si possono usare per misurare un nuovo modello? | [Corpus HD e split per pratica](0044-corpus-emulatore-hd.md) · [Qualsiasi risoluzione e finestra](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) · [Corpus separato genai](0068-corpus-genai-multi-applicativo.md) · [Ruoli dell’archivio storico](0027-ogni-pratica-ha-un-ruolo.md) |
| Cosa serve per aggiungere una vista, uno step o un applicativo al flusso? | [Qualsiasi risoluzione e finestra](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) · [Procedura](../../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo) |

## Desktop offline e distribuzione

- [0041 · Eseguire routing ed estrazione sul desktop senza servizi remoti](0041-edge-agent-solo-offline.md)
- [0030 · I prototipi delle pagine sono distribuiti con l'app, non calcolati all'avvio](0030-prototipi-delle-pagine-distribuiti-con-l-app.md)
- [0003 · Verificare la geometria dei prototipi all’avvio](0003-chiave-cache-prototipi-con-geometria.md)
- [0031 · Il pacchetto contiene il modello DINOv2](0031-modello-dinov2-nel-pacchetto.md)

## Inquadratura e riconoscimento delle pagine

- [0001 · Selezionare e normalizzare la finestra sul monitor acquisito](0001-normalizzazione-inquadratura-frame.md)
- [0042 · Verificare che il frame appartenga a una vista BPER ammessa](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md)
- [0002 · Confrontare le pagine DINOv2 sul contenuto della finestra](0002-riconoscimento-pagina-roi-e-coseno-centrato.md)
- [0038 · Rifiutare una falsa pagina Note quando sono visibili intestazioni tabellari](0038-evidenze-del-router.md)
- [0050 · Leggere dal testo la vista di Gestione Fidi](0050-vista-gestione-fidi-letta-dal-testo.md) · integrata dalla [0065](0065-vista-elenco-letta-dal-testo.md) nei punti 1 e 9
- [0065 · Leggere dal testo la vista dell'Elenco e riconoscere la pagina senza la cornice della finestra che la ospita](0065-vista-elenco-letta-dal-testo.md) · proposta, integrata dalla [0066](0066-applicativo-pagina-e-fase-letti-dal-testo.md)
- [0066 · Riconoscere dal testo l'applicativo, la pagina e la fase di una schermata](0066-applicativo-pagina-e-fase-letti-dal-testo.md) · proposta, integrata dalla [0067](0067-schermo-intero-riconosciuto-per-esempi.md), cambiata dalla [0071](0071-la-testa-decide-lo-scatto.md) (pagina che il testo non nomina)
- [0067 · Riconoscere lo schermo intero con DINOv3, per esempi](0067-schermo-intero-riconosciuto-per-esempi.md) · proposta, integrata dalla [0070](0070-schermo-intero-letto-per-patch.md)
- [0070 · Leggere lo schermo intero per patch con una testa addestrata, in osservazione](0070-schermo-intero-letto-per-patch.md) · proposta, punti 4 e 5 e limite del punto 6 sostituiti dalla [0071](0071-la-testa-decide-lo-scatto.md)
- [0071 · La testa dello schermo decide lo scatto automatico](0071-la-testa-decide-lo-scatto.md) · proposta
- [0072 · Recuperare bordi concordi e distinguere i dettagli PEF](0072-bordi-e-dettagli-pef.md) · proposta
- [0073 · Distinguere il processo mutui dalle viste da acquisire](0073-grafo-mutui-e-desktop.md) · proposta
- [0074 · Chiusura del data entry e confronto con le registrazioni](0074-chiusura-data-entry.md) · proposta, superata dalla [0076](0076-grafo-eseguibile-data-entry.md) per la gestione delle finestre
- [0075 · Catalogo sintetico riproducibile per il percorso mutui](0075-catalogo-mutui.md) · proposta
- [0076 · Grafo eseguibile per analisi e data entry](0076-grafo-eseguibile-data-entry.md) · proposta
- [0077 · Un solo dataset desktop-multiapp per la testa DINOv3](0077-desktop-multiapp.md) · decisione
- [0051 · Verifica delle catture PEF](0051-verifica-delle-catture-pef.md)
- [0052 · Verifica prima dell’export Excel](0052-verifica-prima-dell-export.md) · superata in parte dalla [0056](0056-export-per-pratica-tra-sessioni.md) e dalla [0058](0058-nessun-export-parziale.md)

## Cattura e navigazione per pratica

- [0062 · Separare la configurazione della postazione dal lavoro sulla pratica](0062-cattura-per-operatore.md)
- [0014 · Acquisire per visita e confermare l'esito dell'estrazione](0014-acquisizione-per-visita-con-esito.md)
- [0015 · Eseguire lo scatto manuale nel thread di cattura](0015-scatto-manuale-nel-thread-di-cattura.md)
- [0046 · Isolare il lettore in un processo con concorrenza limitata](0046-processo-locale-di-estrazione.md)
- [0013 · Pubblicare un prefisso contiguo per sessione](0013-risultati-nell-ordine-di-acquisizione.md)
- [0043 · Stato della pratica e blocco della cattura](0043-stato-pratica-e-blocco-cattura.md)
- [0048 · Confrontare la testata della pratica con un’impronta senza OCR](0048-impronta-della-testata.md)

## Sessione operatore, correzioni ed export

- [0039 · Recupero locale delle sessioni dell’operatore](0039-recupero-sessioni.md)
- [0033 · Applicare le correzioni dell’operatore alle righe esportate](0033-correzioni-ed-export.md)
- [0053 · Fondere le righe dei soggetti per soggetto, non per numero di riga](0053-righe-soggetto-come-tuple.md)
- [0055 · Un Excel parziale lo dichiara al proprio interno](0055-excel-parziale-riconoscibile.md) · superata dalla [0056](0056-export-per-pratica-tra-sessioni.md) e dalla [0058](0058-nessun-export-parziale.md)
- [0056 · Un Excel per pratica PEF, completo e unito tra le sessioni](0056-export-per-pratica-tra-sessioni.md) · export parziale superato dalla [0058](0058-nessun-export-parziale.md)
- [0057 · Versioni di export e di acquisizione, con l’operatore registrato](0057-versioni-export-acquisizioni-operatore.md) · versioni parziali superate dalla [0058](0058-nessun-export-parziale.md) · completata dalla [0060](0060-operatore-mancante-e-decisioni-sigillate.md)
- [0058 · Nessun export parziale: una pratica incompleta resta in lavorazione](0058-nessun-export-parziale.md) · completata dalla [0059](0059-chiusura-letture-da-verificare.md)
- [0059 · Una lettura da verificare si chiude in Coda con un motivo](0059-chiusura-letture-da-verificare.md) · completata dalla [0060](0060-operatore-mancante-e-decisioni-sigillate.md)
- [0060 · Senza operatore non si firma, e ogni versione sigilla le decisioni che l’hanno resa completa](0060-operatore-mancante-e-decisioni-sigillate.md)
- [0061 · Conservare insieme i dati dello stesso fido](0061-identita-fido.md)
- [0020 · Separare la pagina sorgente dal gruppo di esportazione](0020-pagina-sorgente-separata-dal-gruppo-export.md)
- [0040 · Assistente daemon in system tray, notifiche non invasive e resilienza di cattura](0040-daemon-system-tray-e-notifiche.md)
- [0045 · Applicare il tema Qt prima del preflight](0045-tema-desktop.md)

## Estrazione VLM da file

- [0047 · Caricare e validare il catalogo dei prompt VLM all’avvio](0047-catalogo-prompt-vlm.md)
- [0021 · Caricare dotenv prima del motore nella GUI Tkinter](0021-dotenv-prima-del-motore-nella-gui-tkinter.md)
- [0016 · Un adapter per famiglia di modelli](0016-adapter-per-famiglia-di-modelli.md)
- [0010 · Applicare il ritaglio VLM solo ai file con inquadratura calibrata](0010-ritaglio-autorizzato-dal-percorso-e-dalla-famiglia.md)
- [0004 · Leggere prima l’identità, poi il contenuto e infine le aree deboli](0004-budget-retry-derivato-dalle-aree.md)
- [0019 · Filtrare i soggetti del retry che riempie una tabella vuota](0019-filtro-soggetti-da-retry-su-tabella-vuota.md)
- [0018 · Appiattire i soggetti con merge e provenienza del vincitore](0018-appiattimento-soggetti-con-merge-e-provenienza.md)

## Identità, decodifica OCR e LiLT

- [0064 · Bloccare la nota quando le due letture dei numeri divergono](0064-doppia-lettura-nota.md)
- [0063 · Verificare la visibilità del riquadro della nota prima di usarne il testo](0063-visibilita-nota-della-richiesta.md)
- [0017 · Identità NDG condivisa tra valutazione e consolidamento](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md)
- [0024 · L'NDG del Fondo di garanzia non è un'identità](0024-ndg-del-fondo-di-garanzia-non-e-identita.md)
- [0026 · Celle Fidi lette per colonna sotto la testata della tabella](0026-celle-fidi-lette-per-colonna.md)
- [0028 · Tabelle Elenco e Soggetti lette per colonna](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md)
- [0022 · Allineare i valori attesi alle parole OCR per addestrare LiLT](0022-addestramento-lilt-da-revisione-umana.md)

## Archivio, corpus e valutazione dei modelli

- [0032 · Conservare schermate e verità della CLI in `data/dataset`](0032-data-in-una-sola-radice.md)
- [0054 · Valutare i codici come identificativi e solo i valori misurabili dell'archivio](0054-valutazione-vlm-identificativi-ed-esiti.md)
- [0027 · Conservare il ruolo e la tracciabilità delle pratiche storiche](0027-ogni-pratica-ha-un-ruolo.md)
- [0044 · Screenshot HD nativi dell'emulatore per i dataset dei modelli](0044-corpus-emulatore-hd.md)
- [0049 · Riconoscere ed estrarre a qualsiasi risoluzione e dimensione di finestra](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)
- [0068 · Corpus separato `genai` per riconoscimento multi-applicativo e distrattori](0068-corpus-genai-multi-applicativo.md)
- [0069 · Lotto 01 come test di robustezza nel ciclo DINOv3](0069-test-robustezza-desktop.md)

## Alternative valutate e rifiutate

- [0034 · Rifiutati LightOnOCR-3, Surya e OXR-1.0 per leggere e dividere le schermate](0034-lightonocr-surya-oxr-rifiutati.md)
- [0036 · Rifiutato ScreenVLM per leggere le schermate](0036-screenvlm-rifiutato.md)

## Corrispondenza con gli ID precedenti

I numeri ritirati restano riservati. Per leggere le misure e le discussioni originali, la revisione Git `33c88e6` contiene tutti i 44 record precedenti.

| ID precedenti | Decisione di riferimento | Motivo |
|---|---|---|
| 0005, 0006 | [0041](0041-edge-agent-solo-offline.md) | Le preferenze fra router ML e LLM sono superate dal vincolo offline. |
| 0008, 0011, 0012 | [0002](0002-riconoscimento-pagina-roi-e-coseno-centrato.md) | Le prove sui prototipi spiegano la scelta distribuita. Il protocollo per i nuovi modelli è nell’ADR 0044. |
| 0007 | [0014](0014-acquisizione-per-visita-con-esito.md) | La conferma su frame invariato è parte del ciclo di una visita. |
| 0009 | [0010](0010-ritaglio-autorizzato-dal-percorso-e-dalla-famiglia.md) | La sola proporzione della finestra autorizzava ritagli errati. |
| 0023 | [0026](0026-celle-fidi-lette-per-colonna.md) | La prima riga visibile e le sue colonne determinano insieme i campi Fidi. |
| 0025 | [0028](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) | Geometria delle righe, colonne dei soggetti e identità di testata sono lette dallo stesso decoder. |
| 0029 | [0032](0032-data-in-una-sola-radice.md) | La pratica di riferimento segue le convenzioni di input e verità della CLI. |
| 0033 | [0033](0033-correzioni-ed-export.md) | Correzioni ed export restano qui. Il tema Qt ha un record autonomo, [0045](0045-tema-desktop.md). |
| 0035 | [0027](0027-ogni-pratica-ha-un-ruolo.md) | Il permesso di leggere i pixel è distinto dall’uso dei valori riservati per scegliere un modello. |
| 0037 | [0043](0043-stato-pratica-e-blocco-cattura.md) | La copertura della navigazione segue il numero pratica PEF verificato. |

[0078 · Esercizi PEF](0078-esercizi-pef.md) riunisce le proposte del ramo `work` numerate in origine 0074 e 0075. I 288 esercizi aggiuntivi sono distinti dai 366 casi mutui.

## Manutenzione

Assegnare un nuovo ID quando cambia una scelta architetturale. Conservare il motivo, le alternative rilevanti, gli effetti e il test o la misura che permettono di verificarla. Aggiornare questo indice e i rimandi quando una decisione viene sostituita, accorpata o divisa.
