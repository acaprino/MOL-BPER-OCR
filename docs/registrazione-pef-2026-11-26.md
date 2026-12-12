# Riscontro su PEF del 26/11/2026

La registrazione dura **19:40,033**, a **1914 × 1076** e **30 fps**. Mostra Nuova PEF 3.0 con il dettaglio PEF 2.0 v1.0.1592. I tempi indicano la posizione nella registrazione. La [guida a PEF](guida-pef.md) identifica questa fonte con **[V26]**.

## Archivio e selezione

L’estrazione ha prodotto **35.401 PNG a risoluzione sorgente** e altrettanti timestamp di presentazione. Il confronto automatico ha esaminato ogni fotogramma e proposto **759 variazioni**, comprese quelle circoscritte come un tooltip o l’apertura di un menu. La revisione usa i PNG originali per verificare lo stato a schermo. L’archivio integrale, i fotogrammi selezionati e i confronti affiancati restano nella directory locale esclusa da Git.

Apri `outputs/pef-video-2026-11-26/index.html` nella copia locale in cui è stata elaborata la registrazione. La galleria offre **54 fotogrammi verificati** con tempo, vista e numero di fotogramma, oltre a **10 confronti affiancati**. L’indice integrale associa ogni PNG al suo timestamp.

## Confronto con l’emulatore

| Tempo | Evidenza osservata | Riscontro nell’emulatore |
|---|---|---|
| 00:08 · BSpace | **Comportamento.** Le mie procedure presenta PEF 3.0 e Scheda Privati come due collegamenti distinti. | L’emulatore apre PEF nella pagina iniziale. La Scheda Privati ha un accesso dedicato nella console F2. |
| 00:15–00:25 · PEF 3.0, Home | **Forma e contenuto.** Il Cruscotto Pratiche mostra sei filtri rapidi, compreso Delibera Automatica. Dopo il caricamento compaiono i grafici ad anello Da lavorare e Lavorate. Il secondo mostra il periodo Ultimo mese. | L’emulatore aggiunge il sesto filtro e passa dai segnaposto a due riepiloghi delle pratiche sintetiche assegnate all’operatore in testata. I controlli dei filtri in Home sono dimostrativi. |
| 01:20–01:25 · PEF 3.0, Ricerca Pratica | **Forma e comportamento.** La scheda NDG / Numero Pratica precede Unità Organizzativa. Il form esteso mostra gli intervalli Data creazione e Data abbandono / delibera, il selettore Archivio e i pulsanti Pulisci e Cerca. | La versione precedente riproduceva i campi principali e la ricerca del catalogo, senza gli intervalli, il selettore Archivio e Pulisci. |
| 01:30 e 07:30 · PEF 3.0, Elenco Pratiche | **Forma e contenuto.** Pratiche in attesa lavorazione in BStore ha contatore, intestazioni e stato vuoto propri. | La seconda tabella e lo stato vuoto sono già riprodotti. |
| 04:42–05:35 · PEF 3.0, Elenco a larghezza ridotta | **Forma.** Nel simulatore di dispositivi del browser, a 400 × 642 l’intestazione mostra il menu a tre linee e le schede e la tabella scorrono. A 941 × 642 si apre la finestra Legenda Icone. | La finestra Legenda Icone è già disponibile. Il menu a tre linee resta una differenza da riprodurre. |
| 07:16–07:52 · PEF 3.0, Tooltip di Elenco Pratiche | **Aspetto e comportamento.** Nei fotogrammi si vedono il tooltip del fumetto ABB, la dicitura Allegati generici e il tooltip del badge 2.0. | L’emulatore dà indicazioni su stato, fase, filiale ed evidenze. Il motivo di abbandono è illustrato su pratiche sintetiche con un testo fittizio. |
| 07:59.933–08:10.700 · PEF 3.0, Allegati | **Comportamento e contenuto.** La graffetta mostra prima il caricamento e poi una finestra con documenti raggruppati per soggetto. La lista ha scorrimento interno. | La graffetta espone il tooltip. La finestra Allegati resta una differenza. Gestione Documentale è già disponibile nel dettaglio PEF 2.0. |
| 08:28.067–08:31.300 · Passaggio da PEF 3.0 a PEF 2.0 | **Comportamento.** La riga ABB osservata offre Visualizza Pratica e Monitoraggio Pratica. Visualizza Pratica apre una scheda con l’occhio, lo spinner e poi Elenco Soggetti in Verifica Preliminare (fotogramma 15.340). | Il menu sulle righe ABB ora propone le due voci, raggiungibili anche da tastiera. Apertura in visualizzazione, spinner e tabella a otto colonne erano già riprodotti. |
| 08:43–08:52 · PEF 2.0, Soggetti | **Comportamento.** Passando sulle denominazioni appaiono tooltip. La colonna Ruolo mostra anche riquadri con più ruoli. | L’emulatore espone denominazione e ruolo nelle celle. I riquadri al passaggio del puntatore restano una differenza. |
| 09:05–09:56 · PEF 2.0, Istruttoria | **Forma e comportamento.** Dal Navigatore si passa a Gestione Fidi e Garanzie con un’attesa (16.421, 09:07.333). Sotto le tabelle compaiono i pannelli aggiuntivi (16.560, 09:11.967). La scheda Note a Istruttoria ha riquadri distinti per la nota precedente e quella corrente (17.893, 09:56.400). | La navigazione, i pannelli dei Fidi e le due sezioni delle Note a Istruttoria erano già presenti. |
| 09:58.700–10:00.667 · PEF 2.0, Note da Richiesta | **Comportamento.** La Nota della richiesta compatta mostra due righe e ha uno scorrimento interno (17.962). Il clic sul titolo espande la nota (18.021). Procedi e Avvia Step Succ. sono disabilitati. | La nota ora si espande e si richiude tramite il titolo in modalità nativa. Il titolo risponde anche alla tastiera. La finestra di cattura mostra la nota espansa. La cattura del corpus HD nativo apre la nota prima dello scatto. |
| 12:30 · PEF 2.0, Nota espansa | **Aspetto.** L’ispezione del campo di testo mostra `12px Arial, Helvetica, sans-serif`, testo nero su fondo bianco. | Il testo della nota usa ora questo carattere in modalità nativa. Il confronto delle misure va fatto a scala equivalente. |
| 16:44–18:59 · PEF 2.0, dettaglio sulla scheda del browser | **Forma e comportamento.** Si vedono la nota espansa, Soggetti da Istruttoria a dieci colonne (30.815, 17:07.133), Fidi e Garanzie, quindi la nuova espansione della nota (34.160, 18:58.633). | Le due varianti di Soggetti, il quadro fidi e i due stati della nota sono disponibili all’interno dell’emulatore. |

## Verifica delle modifiche

Il confronto affiancato usa l’area del browser della registrazione e i render Chrome dell’emulatore a circa **1914 × 903 px**. La barra di navigazione di PEF 2.0 misura **1239 px** nel video e **992 px CSS** nell’emulatore. Il rapporto misurato è circa **1,25**, applicato alla densità del render. Sulla pratica sintetica di confronto la nota compatta occupa **31 px CSS** con scorrimento interno. Una volta espansa occupa **184 px CSS**. Prima della modifica il testo era presentato in blocco su **186 px CSS**. Il carattere misurato nel render passa da **11,87 a 12 px CSS**.

Per PEF 3.0, l’esecuzione su Modal ha passato **20 test browser su 20**. I quattro casi introdotti fallivano sulla versione precedente. Verificano il Cruscotto, il menu ABB e i nuovi tooltip. [Esecuzione Modal](https://modal.com/apps/alfio-caprino/main/ap-OF5G37s9IzrdgbpgiKfx2w)

Per PEF 2.0, due test browser su Modal verificano l’espansione tramite tastiera in modalità nativa e il testo completo nella finestra di cattura. Il test di espansione falliva prima della modifica. [Test delle pagine PEF 2.0](../tests/browser/bper_pef_pages.cjs)

Il test della cattura HD nativa verifica che la nota contenga più di due righe e abbia esito `TRASCRITTO`. Prima dell’espansione automatica la stessa cattura dava `PARZIALE`. [Test della cattura del corpus](../tests/browser/bper_training_capture.cjs)

Le suite complete su Modal hanno registrato **266 test browser passati su 266** e **1.772 test Python passati**, con **22 saltati** e **3 avvisi** nella suite Python. [Esecuzione della suite browser](https://modal.com/apps/alfio-caprino/main/ap-zoeSHo6NBIN9EPw9MCNfVx)

La geometria a schermo dipende da zoom, area visibile del browser e pannelli aperti. Le misure tipografiche ricavate con il pannello Stili riguardano il singolo elemento ispezionato. I fotogrammi della registrazione documentano l’interfaccia e le interazioni. Il corpus dei modelli continua a usare PNG nativi dell’emulatore. [Contratto del corpus](adr/0044-corpus-emulatore-hd.md)
