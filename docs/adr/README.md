# Decisioni architetturali

Aggiornamento del 17 dicembre 2026. Per seguire il percorso di un operatore partire dal grafo 0076, poi consultare il simulatore 0075 e il contratto dei dati 0077. Per un mancato scatto partire dalla testa 0071, dalla visibilità 0042 e dall’identità 0043.

Le decisioni accettate descrivono il contratto dei sorgenti. La [prova dello ZIP Windows](../playbook-edge-agent.md#collaudo-del-pacchetto-windows) riguarda un artefatto preciso. Le proposte implementate nel simulatore attendono conferma operativa. Il [questionario per MOL](../Mutui-BPER-evidenze-e-questionario-MOL.docx) raccoglie i riscontri richiesti.

## Questioni aperte

- Confermare per canale stati, motivi, rientri, 87 requisiti di campo e dodici anomalie.
- Misurare i falsi scatti, la geometria dei dettagli e la doppia lettura della nota su dati separati.
- Verificare sul pacchetto di consegna l’avvio offline, il recupero e il blocco degli export incompleti.

## Applicazioni e configurazione
- [0041 · Distribuzione offline e confine con i client VLM](0041-edge-agent-solo-offline.md) · Accettata
- [0047 · Configurazione, provider e prompt di CLI e Tkinter](0047-catalogo-prompt-vlm.md) · Accettata
- [0004 · Estrazione da file, ritagli e tentativi mirati](0004-budget-retry-derivato-dalle-aree.md) · Accettata

## Esecuzione locale e acquisizione
- [0014 · Visite, scatto manuale e pubblicazione in ordine](0014-acquisizione-per-visita-con-esito.md) · Accettata
- [0046 · Isolamento del processo di estrazione](0046-processo-locale-di-estrazione.md) · Accettata
- [0042 · Geometria del monitor e visibilità della pagina](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md) · Accettata per le guardie. Recupero dei bordi proposto e implementato
- [0071 · DINOv3 sul monitor intero e decisione di cattura](0071-la-testa-decide-lo-scatto.md) · Proposta implementata su indicazione del responsabile
- [0066 · Applicativo, pagina e fase letti dal testo](0066-applicativo-pagina-e-fase-letti-dal-testo.md) · Proposta implementata. Precedenza dello scatto aggiornata dalla 0071

## Fascicoli, ripresa e consegna
- [0043 · Identità della pratica, blocchi e guida di cattura](0043-stato-pratica-e-blocco-cattura.md) · Accettata
- [0039 · Recupero cifrato, bozze e correzioni](0039-recupero-sessioni.md) · Accettata
- [0056 · Consolidamento per pratica, soggetto e fido](0056-export-per-pratica-tra-sessioni.md) · Accettata. Uscita parziale superata dalla 0058
- [0058 · Completezza prima dell’export e chiusura delle letture](0058-nessun-export-parziale.md) · Accettata
- [0060 · Versioni, responsabilità dell’operatore e integrità del registro](0060-operatore-mancante-e-decisioni-sigillate.md) · Accettata

## Testo, identità e dati
- [0017 · Identificativi NDG e valutazione dei dati misurabili](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md) · Accettata
- [0028 · OCR, allineamento LiLT e tabelle di Elenco, Soggetti e Fidi](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) · Accettata
- [0064 · Visibilità della nota e verifica di cifre e segni](0064-doppia-lettura-nota.md) · Accettata
- [0044 · Corpus nativo, ruoli e separazione per pratica](0044-corpus-emulatore-hd.md) · Accettata. La misura unica è solo una colonna di controllo
- [0077 · Dataset desktop, robustezza e selezione della testa](0077-desktop-multiapp.md) · Accettata

## Processo e simulatore
- [0076 · Grafo mutui, passaggio di incarico e fonti video](0076-grafo-eseguibile-data-entry.md) · Proposta implementata. Regole bancarie da validare con MOL
- [0075 · Cataloghi sintetici, esercitazioni PEF e controlli attesi](0075-catalogo-mutui.md) · Proposta implementata per il collaudo

## Esperimenti storici
- [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md) · Superata per il desktop. Conservata come riferimento sperimentale
- [0034 · Alternative OCR e modelli visivi valutati](0034-lightonocr-surya-oxr-rifiutati.md) · Alternative rifiutate nelle prove indicate

## Corrispondenza degli identificativi

Gli ID ritirati rimangono riservati. Il commit `8dd05c6` conserva le versioni precedenti al consolidamento. Per le decisioni già ritirate allora consultare `33c88e6`. Le due proposte del ramo `work` con numeri 0074 e 0075 sono confluite nella 0078 e quindi nella 0075. La 0074 di `develop` riguarda la chiusura del data entry.

| ID precedente | Destinazione | Trattamento |
|---|---|---|
| 0001 | [0042 · Geometria del monitor e visibilità della pagina](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md#adr-0001) | Accorpata |
| 0003 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md#adr-0003) | Storica |
| 0005 | [0041 · Distribuzione offline e confine con i client VLM](0041-edge-agent-solo-offline.md) | Già ritirata |
| 0006 | [0041 · Distribuzione offline e confine con i client VLM](0041-edge-agent-solo-offline.md) | Già ritirata |
| 0007 | [0014 · Visite, scatto manuale e pubblicazione in ordine](0014-acquisizione-per-visita-con-esito.md) | Già ritirata |
| 0008 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md) | Già ritirata |
| 0009 | [0004 · Estrazione da file, ritagli e tentativi mirati](0004-budget-retry-derivato-dalle-aree.md) | Già ritirata |
| 0010 | [0004 · Estrazione da file, ritagli e tentativi mirati](0004-budget-retry-derivato-dalle-aree.md#adr-0010) | Accorpata |
| 0011 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md) | Già ritirata |
| 0012 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md) | Già ritirata |
| 0013 | [0014 · Visite, scatto manuale e pubblicazione in ordine](0014-acquisizione-per-visita-con-esito.md#adr-0013) | Accorpata |
| 0015 | [0014 · Visite, scatto manuale e pubblicazione in ordine](0014-acquisizione-per-visita-con-esito.md#adr-0015) | Accorpata |
| 0016 | [0047 · Configurazione, provider e prompt di CLI e Tkinter](0047-catalogo-prompt-vlm.md#adr-0016) | Accorpata |
| 0018 | [0004 · Estrazione da file, ritagli e tentativi mirati](0004-budget-retry-derivato-dalle-aree.md#adr-0018) | Accorpata |
| 0019 | [0004 · Estrazione da file, ritagli e tentativi mirati](0004-budget-retry-derivato-dalle-aree.md#adr-0019) | Accorpata |
| 0020 | [0056 · Consolidamento per pratica, soggetto e fido](0056-export-per-pratica-tra-sessioni.md#adr-0020) | Accorpata |
| 0021 | [0047 · Configurazione, provider e prompt di CLI e Tkinter](0047-catalogo-prompt-vlm.md#adr-0021) | Accorpata |
| 0022 | [0028 · OCR, allineamento LiLT e tabelle di Elenco, Soggetti e Fidi](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md#adr-0022) | Accorpata |
| 0023 | [0028 · OCR, allineamento LiLT e tabelle di Elenco, Soggetti e Fidi](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) | Già ritirata |
| 0024 | [0017 · Identificativi NDG e valutazione dei dati misurabili](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md#adr-0024) | Accorpata |
| 0025 | [0028 · OCR, allineamento LiLT e tabelle di Elenco, Soggetti e Fidi](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) | Già ritirata |
| 0026 | [0028 · OCR, allineamento LiLT e tabelle di Elenco, Soggetti e Fidi](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md#adr-0026) | Accorpata |
| 0027 | [0044 · Corpus nativo, ruoli e separazione per pratica](0044-corpus-emulatore-hd.md#adr-0027) | Accorpata |
| 0029 | [0044 · Corpus nativo, ruoli e separazione per pratica](0044-corpus-emulatore-hd.md) | Già ritirata |
| 0030 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md#adr-0030) | Storica |
| 0031 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md#adr-0031) | Storica |
| 0032 | [0044 · Corpus nativo, ruoli e separazione per pratica](0044-corpus-emulatore-hd.md#adr-0032) | Accorpata |
| 0033 | [0039 · Recupero cifrato, bozze e correzioni](0039-recupero-sessioni.md#adr-0033) | Accorpata |
| 0035 | [0044 · Corpus nativo, ruoli e separazione per pratica](0044-corpus-emulatore-hd.md) | Già ritirata |
| 0036 | [0034 · Alternative OCR e modelli visivi valutati](0034-lightonocr-surya-oxr-rifiutati.md#adr-0036) | Storica |
| 0037 | [0043 · Identità della pratica, blocchi e guida di cattura](0043-stato-pratica-e-blocco-cattura.md) | Già ritirata |
| 0038 | [0002 · DINOv2 e prototipi storici](0002-riconoscimento-pagina-roi-e-coseno-centrato.md#adr-0038) | Storica |
| 0040 | [0041 · Distribuzione offline e confine con i client VLM](0041-edge-agent-solo-offline.md#adr-0040) | Accorpata |
| 0045 | [0041 · Distribuzione offline e confine con i client VLM](0041-edge-agent-solo-offline.md#adr-0045) | Accorpata |
| 0048 | [0043 · Identità della pratica, blocchi e guida di cattura](0043-stato-pratica-e-blocco-cattura.md#adr-0048) | Accorpata |
| 0049 | [0044 · Corpus nativo, ruoli e separazione per pratica](0044-corpus-emulatore-hd.md#adr-0049) | Accorpata |
| 0050 | [0066 · Applicativo, pagina e fase letti dal testo](0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0050) | Sostituita in parte |
| 0051 | [0043 · Identità della pratica, blocchi e guida di cattura](0043-stato-pratica-e-blocco-cattura.md#adr-0051) | Accorpata |
| 0052 | [0058 · Completezza prima dell’export e chiusura delle letture](0058-nessun-export-parziale.md#adr-0052) | Storica |
| 0053 | [0056 · Consolidamento per pratica, soggetto e fido](0056-export-per-pratica-tra-sessioni.md#adr-0053) | Accorpata |
| 0054 | [0017 · Identificativi NDG e valutazione dei dati misurabili](0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md#adr-0054) | Accorpata |
| 0055 | [0058 · Completezza prima dell’export e chiusura delle letture](0058-nessun-export-parziale.md#adr-0055) | Storica |
| 0057 | [0060 · Versioni, responsabilità dell’operatore e integrità del registro](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057) | Sostituita in parte |
| 0059 | [0058 · Completezza prima dell’export e chiusura delle letture](0058-nessun-export-parziale.md#adr-0059) | Accorpata |
| 0061 | [0056 · Consolidamento per pratica, soggetto e fido](0056-export-per-pratica-tra-sessioni.md#adr-0061) | Accorpata |
| 0062 | [0043 · Identità della pratica, blocchi e guida di cattura](0043-stato-pratica-e-blocco-cattura.md#adr-0062) | Accorpata |
| 0063 | [0064 · Visibilità della nota e verifica di cifre e segni](0064-doppia-lettura-nota.md#adr-0063) | Accorpata |
| 0065 | [0066 · Applicativo, pagina e fase letti dal testo](0066-applicativo-pagina-e-fase-letti-dal-testo.md#adr-0065) | Sostituita in parte |
| 0067 | [0071 · DINOv3 sul monitor intero e decisione di cattura](0071-la-testa-decide-lo-scatto.md#adr-0067) | Storica |
| 0068 | [0077 · Dataset desktop, robustezza e selezione della testa](0077-desktop-multiapp.md#adr-0068) | Storica |
| 0069 | [0077 · Dataset desktop, robustezza e selezione della testa](0077-desktop-multiapp.md#adr-0069) | Storica |
| 0070 | [0071 · DINOv3 sul monitor intero e decisione di cattura](0071-la-testa-decide-lo-scatto.md#adr-0070) | Storica |
| 0072 | [0042 · Geometria del monitor e visibilità della pagina](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md#adr-0072) | Accorpata |
| 0073 | [0076 · Grafo mutui, passaggio di incarico e fonti video](0076-grafo-eseguibile-data-entry.md#adr-0073) | Storica |
| 0074 | [0076 · Grafo mutui, passaggio di incarico e fonti video](0076-grafo-eseguibile-data-entry.md#adr-0074) | Sostituita in parte |
| 0078 | [0075 · Cataloghi sintetici, esercitazioni PEF e controlli attesi](0075-catalogo-mutui.md#adr-0078) | Accorpata |

## Manutenzione

Riservare un nuovo numero alle decisioni che cambiano il contratto. Registrare contesto, scelta, alternative, stato, impatto e prova ripetibile. Mantenere in questo indice la destinazione dei riferimenti precedenti.
