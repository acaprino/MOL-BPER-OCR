# language: it
Funzionalità: Stato e transizioni della cattura PEF

  Scenario: Elenco Soggetti resta da verificare senza i dati del primo soggetto
    Dato le Note confermano la pratica 10031
    Quando Elenco Soggetti restituisce solo l'anagrafica della testata
    Allora Elenco Soggetti è da riacquisire e l'export richiede conferma

  Scenario: Da Gestione Fidi si può passare direttamente alle Note
    Dato Gestione Fidi è la vista confermata della pratica 10031
    Quando l'operatore passa direttamente alle Note
    Allora i tooltip facoltativi non bloccano la transizione

  Scenario: Un timeout di una vista da identificare si risolve con la rilettura dello stesso scatto
    Dato la pratica 10031 è confermata
    Quando uno scatto di Gestione Fidi va in timeout
    Allora un'altra schermata della famiglia Fidi lascia il timeout aperto
    E la rilettura riuscita dello stesso scatto chiude il timeout come tooltip IPOTECA

  Scenario: La classificazione OCR di Fidi aggiorna la visita esistente in Mappa
    Dato Mappa mostra Gestione Fidi in coda
    Quando la stessa visita viene identificata come tooltip IPOTECA
    Allora la cronologia mostra una sola visita con il nome del tooltip

  Scenario: Consultare più risultati di ricerca lascia esportabile la pratica precedente
    Dato la pratica 10031 è confermata
    Quando l'elenco di ricerca mostra più pratiche senza identificare una riga
    Allora la consultazione compare in Coda e l'export resta disponibile

  Scenario: Un errore di lettura dell'elenco richiede una verifica per l'export
    Dato la pratica 10031 è confermata
    Quando una lettura dell'elenco va in timeout
    Allora l'export segnala la lettura fallita

  Scenario: La fase PEF si aggiorna durante la lavorazione
    Dato la pratica 10031 è confermata
    Quando due riletture verificate dell'elenco mostrano a pari confidenza IST e poi PRO
    Allora la fase PEF pubblicata per 10031 è PRO

  Scenario: Lo scatto manuale richiede la finestra PEF intera
    Dato il localizzatore rileva una finestra PEF visibile in parte
    Quando l'operatore richiede uno scatto manuale di Elenco Soggetti
    Allora la Coda resta vuota e la guida chiede di scoprire la finestra

  Scenario: Una lettura veloce aspetta le acquisizioni precedenti
    Dato due letture della stessa sessione sono in esecuzione
    Quando la seconda è pronta mentre la prima è ancora bloccata
    Allora i risultati entrano in Dati estratti nell'ordine degli scatti
