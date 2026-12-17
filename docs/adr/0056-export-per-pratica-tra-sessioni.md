# 0056 — Consolidamento per pratica, soggetto e fido

**Stato** · Accettata. Uscita parziale superata dalla 0058  
**Origine** · 11/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0020, 0053, 0061

## Motivazione e scelta

L’Excel raccoglie le letture della stessa pratica tra sessioni. La pagina sorgente rimane distinguibile dal gruppo di destinazione. La posizione di una riga cambia quando si scorre una tabella, perciò l’unione richiede identificativi compatibili.

## Conseguenze e limiti

Applicare le regole della 0058 prima di scrivere il file e sigillare l’esito secondo la 0060. Per i fidi conservare gli zeri iniziali. Evitare di completare un importo con la riga di un altro rapporto.

<a id="adr-0056"></a>

## Un Excel per pratica PEF, completo e unito tra le sessioni

La 0058 prevale su ogni precedente possibilità di produrre un file parziale.

- **Interessa:** `src/edge-agent/local_extraction_client.py`, `src/edge-agent/practice_consolidation.py` (`consolidate_practice()`), `src/edge-agent/practice_versions.py` (`PracticeExportStatus`, `contradicted_corrections()`), `src/edge-agent/capture_navigation.py`, `src/edge-agent/ui/workbook_export.py`, `src/edge-agent/ui/data_table_tab.py`, `src/edge-agent/ui/capture_tab.py`, `src/edge-agent/ui/navigation_card.py`, `src/edge-agent/workers/capture/bper_capture_worker.py`, `src/edge-agent/recovery_export.py`
- **Test:** `tests/test_practice_export.py`, `tests/test_practice_across_sessions.py`, `tests/test_practice_coverage.py`, `tests/test_workbook_export_coverage.py`, `tests/test_practice_data_tab.py`, `tests/test_recovery_export.py`, `tests/test_bper_capture_lifecycle.py`

**Un file per numero PEF.** «Esporta pratica N» scrive `pratica-<N>_v<K>.xlsx`, una riga e 45 colonne, con i dati di tutte le sessioni che hanno letto la pratica. Il numero di versione è descritto nell’[ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057). Un file esistente non viene mai sovrascritto: l’operatore sceglie un’altra cartella.

**Unione tra sessioni.**

- Dentro una sessione ogni campo è scelto con `pick_best()`, come nella riga della sessione.
- Tra sessioni vince la sessione che ha letto il campo più di recente, non la confidenza più alta: la pratica può cambiare tra una sessione e l’altra. Una sessione che non legge il campo non cancella il valore di un’altra.
- `stato` e `fase` letti dall’elenco seguono l’ora di acquisizione. Le righe dei soggetti si fondono per soggetto ([ADR 0053](0056-export-per-pratica-tra-sessioni.md#adr-0053)).
- Le correzioni dell’operatore valgono per la pratica, non per la sessione: vince l’ultima. Una lettura acquisita dopo una correzione che legge un altro valore non la sostituisce, ma è segnalata nel riepilogo della pratica e nel dialogo di export («Letture successive diverse dalla correzione dell’operatore»).

**Export completo solo se la pratica è completa.** Il dialogo «Pratica non completa» elenca cosa manca: letture in sospeso o da verificare, viste obbligatorie da acquisire, NDG diversi tra sessioni, modifiche non confermate, archivio non scrivibile. Offre ciò che sblocca la pratica:

- **«Vista non disponibile: <vista>…»** con motivo obbligatorio, per una vista che la banca non mostra. Il motivo resta nello storico e nel foglio «Versioni».
- **«Escludi Sessione N…»** con motivo obbligatorio, quando una sessione ha letto la pratica su un NDG diverso. Una sessione esclusa resta consultabile con la sua riga in sola lettura e si può riammettere.
- **«Esporta parziale…»** con motivo obbligatorio: scrive `pratica-<N>_v<K>-PARZIALE.xlsx`, versionato, con il foglio «Stato export» che riporta i blocchi e il motivo.
- **«Salva copia non registrata…»** quando l’archivio non scrive ([ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057)).

**Righe senza numero PEF.** Le sessioni lette prima del numero PEF tengono l’Excel per sessione, non versionato, con le regole degli ADR 0052 e 0055.

**Dove l’operatore lo vede.**

- In **Dati estratti** il pulsante diventa «Esporta pratica N» sulla riga di una pratica, con «Storico versioni» e il riepilogo: ultima versione, modifiche dopo l’export, viste mancanti, sessioni in cui la pratica è presente.
- La **Guida alla pratica** mostra «Pratica N presente anche in Sessione …» e «Per l’export completo mancano: …».
- All’avvio la sessione di cattura proposta è «Nuova sessione». Le sessioni recuperate restano nell’elenco, con la data.
- Se l’operatore consulta una sessione diversa da quella in cattura, una barra lo dice e riporta alla sessione di cattura.
- La chiusura con pratiche non esportate le elenca come «Pratica N».

**Esportazione di emergenza.** `--recovery-export` scrive un file `-PARZIALE` versionato per ogni pratica e l’Excel per sessione delle righe senza numero ([ADR 0057](0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057)).

### Alternative valutate

- **Un Excel per sessione, con le pratiche ripetute.** È il comportamento precedente: più file per la stessa pratica e nessun file completo.
- **Confidenza più alta tra sessioni.** Una lettura vecchia ma nitida vincerebbe su una recente di un dato cambiato.
- **Export forzato senza motivo.** Il file parziale non direbbe perché è stato consegnato così.

### Conseguenze e verifica

La guida della singola sessione chiede ancora le viste acquisite altrove. La scheda dice cosa manca all’export completo della pratica.

`tests/test_practice_export.py` verifica l’unione tra sessioni, il valore più recente, la segnalazione delle letture che contraddicono una correzione, i blocchi, l’esclusione e la riammissione. `tests/test_practice_across_sessions.py` verifica la regola di unione su letture costruite. `tests/test_workbook_export_coverage.py` verifica il dialogo «Pratica non completa», la vista non disponibile, l’esclusione, l’export parziale con motivo e il file esistente. `tests/test_practice_data_tab.py` verifica pulsanti, riepilogo, barra della sessione di cattura e celle in sola lettura.

<a id="adr-0020"></a>

## Separare la pagina sorgente dal gruppo di esportazione

- **Interessa:** `extraction/field_definitions.py`, `extraction/page_definitions.py`, `extraction/canonical_mapping.py`, `edge-agent/excel_export.py`
- **Test:** `tests/test_page_metadata.py`, `tests/test_excel_export.py`

`CANONICAL_FIELD_DEFINITIONS.page_key` indica la pagina sorgente. I tredici campi
privati usano `scheda_privati`, con nome e alias in `page_definitions.py`.
Le voci canoniche emettono quindi `page_key="scheda_privati"` e
`page_name="Scheda Privati"` senza aggiungere nuove chiavi al payload.

Per quei campi `export_group_key="note_da_richiesta"` conserva il gruppo
precedente. `resolve_field_export_group_key()` è l'unico risolutore del gruppo,
con fallback al `page_key` per le altre definizioni. Excel e ordinamento canonico
lo usano per mantenere l'ordine esistente. `ColumnSpec.page_key` e `page_name`
restano i nomi del gruppo visualizzato, non la pagina sorgente del campo.

`CANONICAL_PAGE_NAMES` descrive cinque pagine sorgenti; `PAGE_SHEET_ORDER` resta
l'ordine dei quattro gruppi di export. Le 45 colonne, le bande unite e i campi
NDG/denominazione iniziali restano quelli precedenti. Questa modifica non
aggiunge template o pagine al catalogo del router e non filtra i retry per pagina.

### Alternative valutate

- **Aggiungere un quinto gruppo Excel.** Correggerebbe anche l'etichetta visiva,
  ma cambierebbe un contratto esistente senza necessità per correggere i metadati.
- **Conservare `page_key` errato e aggiungere un secondo metadato sorgente.**
  Lascerebbe ambigua la funzione già usata per risolvere la pagina di un campo.
- **Duplicare la corrispondenza nell'export.** Creerebbe un elenco parallelo dei
  tredici campi, con possibilità di divergenza dalle definizioni canoniche.

### Conseguenze e verifica

I consumatori dei metadati canonici ricevono ora la pagina corretta per quei
tredici campi. Chi dipendeva dall'etichetta errata deve usare il risolutore del
gruppo per ricostruire il layout precedente. L'ordine delle voci resta compatibile
con tale layout, quindi non è un raggruppamento ordinato per pagina sorgente.

I test verificano ciascun campo privati e gli alias della pagina. L'export è
protetto da aspettative esplicite per tutte le 45 posizioni delle colonne e per
nomi e intervalli delle quattro bande Excel, senza derivare l'atteso dai mapping
modificati. La pagina delle note conserva la propria identità.

<a id="adr-0053"></a>

## Fondere le righe dei soggetti per soggetto, non per numero di riga

- **Interessa:** `src/edge-agent/practice_consolidation.py`
- **Test:** `tests/test_subject_tuples.py`

Una riga di soggetto `(ndg_i, denominazione_i, ruolo_i)` si fonde con le altre letture dello **stesso soggetto**, mai con la riga che ha lo stesso numero in un altro scatto.

- Il soggetto si riconosce fra gli scatti dall'NDG del soggetto normalizzato con `normalize_ndg()`, non dal numero della riga.
- Una riga con un NDG mai visto, ma con la stessa denominazione (senza differenze di maiuscole e spazi) di un soggetto già noto, è una lettura sbagliata dell'NDG di quel soggetto. Vale solo se nessun'altra riga dello stesso scatto è già associata a quel soggetto per NDG o per denominazione: due righe dello stesso scatto sono sempre due soggetti, anche se omonimi.
- Riconosciuto il soggetto, ogni cella (NDG compreso) si sceglie con `pick_best()` fra le sue letture: il non nullo prevale, poi la confidenza maggiore, a parità resta la cella già conservata. Letture parziali dello stesso soggetto si completano, e una lettura più sicura dell'NDG sostituisce quella sbagliata. Le celle combinate appartengono sempre allo stesso soggetto, quindi non si crea un soggetto inesistente.
- I soggetti occupano le righe 1-4 nell'ordine in cui sono stati visti la prima volta. Una lettura migliore aggiorna le celle senza spostare la riga.
- Una riga senza NDG leggibile non identifica un soggetto. Viene scartata se la pratica ha almeno un soggetto con NDG. Se nessun NDG di soggetto è stato letto, le righe senza NDG si fondono per numero di riga come tuple intere: si conserva la tupla con più celle lette e, a parità, con la cella letta più debole più sicura, perché senza identità non si può sapere se due righe con lo stesso numero sono la stessa persona.
- Gli altri 33 campi continuano a usare `pick_best()`, e stato e fase dell'elenco verificato continuano a seguire l'ordine degli scatti.
- Le correzioni dell'operatore sui campi numerati si applicano dopo la fusione e prevalgono, come stabilito dall'[ADR 0033](0039-recupero-sessioni.md#adr-0033). Ogni cella conserva la forma `value`, `confidence`, `evidence_text`, `section` usata dalla tabella e da Excel.

### Alternative valutate

- **Continuare a fondere per cella e per numero di riga.** Produce soggetti inesistenti quando le righe scorrono fra gli scatti.
- **Fondere le tuple per numero di riga.** Mantiene l'integrità della tupla, ma con un marcatore perso associa la stessa riga a soggetti diversi e duplica gli NDG.
- **Conservare per ogni NDG la tupla intera migliore.** Era la prima versione di questa decisione. Perde informazione: due letture parziali dello stesso NDG, una con il nome e una con il ruolo, restano incomplete. Inoltre un NDG letto male restava per sempre un soggetto distinto: la lettura corretta successiva compariva come un'altra riga, con la stessa persona due volte, o veniva esclusa se i soggetti erano già quattro.
- **Riconoscere anche le righe senza NDG dalla denominazione.** Una denominazione letta male creerebbe un soggetto in più. Le righe senza NDG restano quindi solo nelle sessioni in cui nessun NDG di soggetto è leggibile.

### Conseguenze e verifica

Un NDG letto male si corregge solo se la stessa riga porta anche la denominazione letta uguale. Un NDG letto male insieme a una denominazione letta male crea un soggetto distinto; se i soggetti distinti superano quattro, si esportano i primi quattro visti. Non si scartano in base al formato per non perdere un soggetto reale.

Due omonimi con NDG diversi restano distinti quando compaiono nello stesso scatto, come accade nella vista Elenco Soggetti che li elenca insieme. Se uno scatto mostrasse soltanto un omonimo mai visto, verrebbe fuso con l'altro: è un caso raro che si accetta in cambio della correzione degli NDG letti male.

Resta un limite noto fuori dal desktop: la pipeline VLM della CLI e della GUI Tkinter (`src/extraction/pipeline.py`, passaggio di appiattimento dell'[ADR 0018](0004-budget-retry-derivato-dalle-aree.md#adr-0018)) confronta ancora ogni campo numerato con la tabella `soggetti` cella per cella. Questa decisione non la modifica.

`tests/test_subject_tuples.py` verifica, sul percorso live per numero PEF e su quello storico per NDG, che righe scalate fra due scatti restino attribuite al proprio soggetto; il completamento di letture parziali e la scelta per cella più sicura dello stesso soggetto; la sostituzione di un NDG letto male senza duplicare la persona, con tre e con quattro soggetti; gli omonimi nello stesso scatto; l'identità per NDG normalizzato; il trattamento delle righe senza NDG; l'ordine di prima apparizione e la precedenza delle correzioni.

<a id="adr-0061"></a>

## Conservare insieme i dati dello stesso fido

Numero fido, rapporto, descrizione, scadenza, importo e tipo operazione appartengono alla stessa riga. Due letture si completano a vicenda solo quando hanno almeno un identificativo in comune tra numero fido e rapporto e concordano su tutti gli identificativi confrontabili. Gli zeri iniziali sono significativi.

- Nella stessa sessione si conserva il primo fido completo. La vista 5 richiede numero fido, descrizione e importo. Fra righe parziali si privilegia quella con numero fido, poi quella con rapporto, poi la più completa. A parità prevale la prima. Per lo stesso fido resta la scelta per confidenza.
- Tra sessioni si parte dal fido identificato letto più di recente. I dati delle letture compatibili seguono la precedenza temporale della 0056. Una riga priva di identificativi può essere conservata da sola.
- Le correzioni confermate dall’operatore restano prioritarie. Il raggruppamento storico basato sul solo NDG rimane invariato.

Il controllo separa letture diverse. Un errore già presente dentro un singolo scatto richiede ancora il confronto della prima riga con il gestionale.

Il client verifica inoltre il formato del numero pratica prima di pubblicare il risultato, con la stessa regola dello storico. Valori strutturati al posto di una cella o confidenze non valide producono un errore della lettura. Il progressivo resta disponibile per il recupero e le letture successive possono proseguire.

### Verifica

[Consolidamento per pratica e fra sessioni](../../tests/test_practice_across_sessions.py) · [Rilettura del file Excel dopo il recupero](../../tests/test_practice_export.py) · [Letture non valide e continuità della coda](../../tests/test_local_extraction_client.py).
