# Pratiche ricercabili nell’emulatore BPER

## Percorso mutui con 366 casi

Avvia il simulatore e premi **F3** oppure apri [Ricerca incarichi](http://127.0.0.1:8765/?percorso=qsearch&guida=1). Nel [catalogo dei mutui](../data/processo-mutui/catalogo.csv) trovi numero di pratica, incarico, NDG e risultato atteso. La [guida alle esercitazioni](README.md#catalogo-dei-366-esercizi) spiega come filtrare, riprodurre gli audit e rigenerare il catalogo.

## Ricerca nel catalogo PEF per OCR

1. Avvia `bper-emulator\run_bper_emulator.bat`.
2. [Apri Ricerca Pratica](http://127.0.0.1:8765/#ricerca).
3. Incolla il numero in **N° PRATICA** e premi **Invio**. Puoi usare anche il campo **NDG RICHIEDENTE**.

## Esercitazioni aggiuntive

La ricerca predefinita comprende anche i numeri `89000001`–`89000288`. I primi 48 sono gli esercizi di riferimento. Dal numero `89000049` ci sono [240 casi di collaudo](../data/processo-mutui/collaudo-pef.jsonl) in gruppi di quattro. In ogni gruppo trovi una pratica regolare, una con un problema documentale, una con un errore nella proposta e una in una fase successiva, restituita, sospesa o conclusa. Apri la [guida alle prove operative](README.md#come-provare-i-nuovi-casi) per le istruzioni. L’[atlante](../data/processo-mutui/indice.html) permette di cercare il caso, scegliere il filmato al minuto indicato e aprire il simulatore. Il [catalogo delle esercitazioni](../data/processo-mutui/pratiche-pef.csv) riporta i codici di prodotto e i controlli per ogni variante.

| Pratica | Situazione da verificare |
|---|---|
| `89000003` | Ristrutturazione della seconda casa, due richiedenti e un garante. Manca il piano SAL. |
| `89000006` | La garanzia 456 differisce dalla 457 attesa per questo caso. La pratica risulta abbandonata. |
| `89000014` | PEF abbandonata per rinuncia con incarico Q-Task ancora aperto. |
| `89000016` e `89000017` | Due pratiche bloccate con Fidi e Note indisponibili. La seconda ha un’ipoteca di secondo grado. |
| `89000021` | Domanda di perizia presente, ma senza firma. |
| `89000023` | Il comando **Refresh** aggiorna i dati anagrafici e sblocca l’avanzamento. |
| `89000025`–`89000028` | Surroga CONSAP all’80% e tre configurazioni di garanzia al 50%, 85% e 90%. |
| `89000029` | Voucher senza immobile individuato. Il prezzo di acquisto resta vuoto. |
| `89000031` | Consolidamento di due rapporti preesistenti. |
| `89000032` e `89000033` | Costruzione della prima e della seconda casa con durate e preammortamenti diversi. |
| `89000038` | Surroga di surroga con cessione del credito. |
| `89000042`–`89000044` | Immobili da donazione, successione e asta. |
| `89000045` e `89000046` | Variabile BCE e variabile con CAP. |

## Cinque pratiche da provare

| N° pratica | Caso |
| --- | --- |
| `99000002` | Surroga |
| `99000005` | Prima casa con garanzia CONSAP |
| `99000006` | Acquisto con lavori e due linee di credito |
| `99000068` | Pratica abbandonata (ABB) |
| `99000078` | Pratica in attesa (ATT) |

## Catalogo predefinito (78 pratiche)

| N° pratica | NDG richiedente | Denominazione | Scenario | Stato |
| --- | --- | --- | --- | --- |
| `99000001` | `90000001` | ALBA MARTINA | Acquisto prima casa | LAV |
| `99000002` | `91000010` | D'AMICO ANDREA | Surroga | LAV |
| `99000003` | `91000020` | FERRANTI SOFIA | Ristrutturazione | LAV |
| `99000004` | `91000030` | DELLA TORRE GIAN PAOLO | Acquisto seconda casa | SOSP |
| `99000005` | `91000040` | RIVA ROSSELLA | Prima casa con garanzia pubblica | LAV |
| `99000006` | `91000050` | FIORAVANTI MASSIMO | Acquisto con lavori | LAV |
| `99000007` | `91000060` | ORTOLANI SERENA | Liquidità ipotecaria | LAV |
| `99000008` | `91000070` | BELLINI DAVIDE | Mutuo tramite mediatore | LAV |
| `99000009` | `91000080` | ROSSATO ANNA | Acquisto prima casa | SOSP |
| `99000010` | `91000090` | SERRAVALLE ALESSANDRO | Surroga | LAV |
| `99000011` | `91000100` | D'ANGELO MARTA | Ristrutturazione | LAV |
| `99000012` | `91000110` | PISANI ALESSIO | Acquisto seconda casa | LAV |
| `99000013` | `91000120` | PAGANINI GIORGIA | Prima casa con garanzia pubblica | LAV |
| `99000014` | `09000013` | PELLEGRINI LUCA | Acquisto con lavori | SOSP |
| `99000015` | `91000140` | MONTANARI FRANCESCA | Liquidità ipotecaria | LAV |
| `99000016` | `91000150` | D'URBINO MATTIA | Mutuo tramite mediatore | LAV |
| `99000017` | `91000160` | COSTANTINI CHIARA | Acquisto prima casa | LAV |
| `99000018` | `91000170` | MARCHESI FRANCESCO | Surroga | LAV |
| `99000019` | `91000180` | LO PRESTI DANIELA | Ristrutturazione | SOSP |
| `99000020` | `91000190` | DE LUCA PIETRO | Acquisto seconda casa | LAV |
| `99000021` | `91000200` | FONTANESI ISABELLA | Prima casa con garanzia pubblica | LAV |
| `99000022` | `91000210` | GENTILI FILIPPO | Acquisto con lavori | LAV |
| `99000023` | `91000220` | VENTURINI GIULIA | Liquidità ipotecaria | LAV |
| `99000024` | `91000230` | CASAGRANDE MARCO | Mutuo tramite mediatore | SOSP |
| `99000025` | `91000240` | LICATA EMANUELA | Acquisto prima casa | LAV |
| `99000026` | `91000250` | CARBONE NICOLA | Surroga | LAV |
| `99000027` | `09000026` | MANFRINI MARIA ELENA | Ristrutturazione | LAV |
| `99000028` | `91000270` | DE SANTIS GIUSEPPE | Acquisto seconda casa | LAV |
| `99000029` | `91000280` | VIGANÒ ELENA | Prima casa con garanzia pubblica | SOSP |
| `99000030` | `91000290` | FALCONE ANDREA | Acquisto con lavori | LAV |
| `99000031` | `91000300` | PIETRANGELI SOFIA | Liquidità ipotecaria | LAV |
| `99000032` | `91000310` | BELLUCCI GIAN PAOLO | Mutuo tramite mediatore | LAV |
| `99000033` | `91000320` | ALBAVALLE ANDREA | Acquisto prima casa | LAV |
| `99000034` | `91000330` | D'AMICO SOFIA | Surroga | SOSP |
| `99000035` | `91000340` | FERRANTI GIAN PAOLO | Ristrutturazione | LAV |
| `99000036` | `91000350` | DELLA TORRE ROSSELLA | Acquisto seconda casa | LAV |
| `99000037` | `91000360` | RIVA MASSIMO | Prima casa con garanzia pubblica | LAV |
| `99000038` | `91000370` | FIORAVANTI SERENA | Acquisto con lavori | LAV |
| `99000039` | `91000380` | ORTOLANI DAVIDE | Liquidità ipotecaria | SOSP |
| `99000040` | `09000039` | BELLINI ANNA | Mutuo tramite mediatore | LAV |
| `99000041` | `91000400` | ROSSATO ALESSANDRO | Acquisto prima casa | LAV |
| `99000042` | `91000410` | SERRAVALLE MARTA | Surroga | LAV |
| `99000043` | `91000420` | D'ANGELO ALESSIO | Ristrutturazione | LAV |
| `99000044` | `91000430` | PISANI GIORGIA | Acquisto seconda casa | SOSP |
| `99000045` | `91000440` | PAGANINI LUCA | Prima casa con garanzia pubblica | LAV |
| `99000046` | `91000450` | PELLEGRINI FRANCESCA | Acquisto con lavori | LAV |
| `99000047` | `91000460` | MONTANARI MATTIA | Liquidità ipotecaria | LAV |
| `99000048` | `91000470` | D'URBINO CHIARA | Mutuo tramite mediatore | LAV |
| `99000049` | `91000480` | COSTANTINI FRANCESCO | Acquisto prima casa | SOSP |
| `99000050` | `91000490` | MARCHESI DANIELA | Surroga | LAV |
| `99000051` | `91000500` | LO PRESTI PIETRO | Ristrutturazione | LAV |
| `99000052` | `91000510` | DE LUCA ISABELLA | Acquisto seconda casa | LAV |
| `99000053` | `09000052` | FONTANESI FILIPPO | Prima casa con garanzia pubblica | LAV |
| `99000054` | `91000530` | GENTILI GIULIA | Acquisto con lavori | SOSP |
| `99000055` | `91000540` | VENTURINI MARCO | Liquidità ipotecaria | LAV |
| `99000056` | `91000550` | CASAGRANDE EMANUELA | Mutuo tramite mediatore | LAV |
| `99000057` | `91000560` | LICATA NICOLA | Acquisto prima casa | LAV |
| `99000058` | `91000570` | CARBONE MARIA ELENA | Surroga | LAV |
| `99000059` | `91000580` | MANFRINI GIUSEPPE | Ristrutturazione | SOSP |
| `99000060` | `91000590` | DE SANTIS ELENA | Acquisto seconda casa | LAV |
| `99000061` | `91000600` | VIGANÒ ANDREA | Prima casa con garanzia pubblica | LAV |
| `99000062` | `91000610` | FALCONE SOFIA | Acquisto con lavori | LAV |
| `99000063` | `91000620` | PIETRANGELI GIAN PAOLO | Liquidità ipotecaria | LAV |
| `99000064` | `91000630` | BELLUCCI ROSSELLA | Mutuo tramite mediatore | SOSP |
| `99000065` | `91000640` | ALBAVALLE SOFIA | Surroga | LAV |
| `99000066` | `09000065` | D'AMICO GIAN PAOLO | Ristrutturazione | LAV |
| `99000067` | `91000660` | FERRANTI ROSSELLA | Acquisto seconda casa | APP |
| `99000068` | `91000670` | DELLA TORRE MASSIMO | Prima casa con garanzia pubblica | ABB |
| `99000069` | `91000680` | RIVA SERENA | Acquisto con lavori | APP |
| `99000070` | `91000690` | FIORAVANTI DAVIDE | Liquidità ipotecaria | ABB |
| `99000071` | `91000700` | ORTOLANI ANNA | Acquisto prima casa | APP |
| `99000072` | `91000710` | BELLINI ALESSANDRO | Surroga | ABB |
| `99000073` | `91000720` | ROSSATO MARTA | Mutuo tramite mediatore | ABB |
| `99000074` | `91000730` | SERRAVALLE ALESSIO | Mutuo tramite mediatore | APP |
| `99000075` | `91000740` | D'ANGELO GIORGIA | Mutuo tramite mediatore | ABB |
| `99000076` | `91000750` | PISANI LUCA | Acquisto con lavori | LAV |
| `99000077` | `91000760` | PAGANINI FRANCESCA | Liquidità ipotecaria | APP |
| `99000078` | `91000770` | PELLEGRINI MATTIA | Acquisto prima casa | ATT |

## Profili aggiuntivi

Per cambiare catalogo, ferma il server con **Ctrl+C** e avvia uno dei comandi dalla cartella del progetto.

### Profilo 01 (32 pratiche)

```powershell
.\bper-emulator\run_bper_emulator.bat --profiles bper-emulator\profiles\generated-set-01.json
```

| N° pratica | NDG richiedente | Denominazione | Scenario | Stato |
| --- | --- | --- | --- | --- |
| `99100938` | `95742058` | ZACCHERINI SOFIA | Prima casa con garanzia pubblica | SOSP |
| `99101573` | `95649027` | CALTABIANO DAVIDE | Acquisto con lavori | LAV |
| `99101946` | `95503981` | SANTAGOSTINO VALVERDE GIAN MARCO | Prima casa con garanzia pubblica | LAV |
| `99102318` | `95871542` | CAPORASO DEL VECCHIO MARIA ADELAIDE | Liquidità ipotecaria | LAV |
| `99102874` | `95406318` | DELL'ACQUAFREDDA MARIA ANTONIETTA | Surroga | LAV |
| `99103045` | `95185340` | LO CASCIO BONFIGLIO ANNA MARIA LUISA | Acquisto prima casa | SOSP |
| `99103519` | `95153896` | DI TOMMASO ARMANDO | Liquidità ipotecaria | SOSP |
| `99103897` | `95955148` | VIGLIONE ARIANNA | Acquisto prima casa | SOSP |
| `99104217` | `95831207` | GUALANDRI SIMONE | Acquisto prima casa | LAV |
| `99104498` | `95127438` | DE BERNARDINIS VALLEROSA FRANCESCO | Liquidità ipotecaria | LAV |
| `99104783` | `95218706` | CAPECCHI ROBERTO | Surroga | SOSP |
| `99105671` | `95860317` | DI FEBO ALESSIA | Prima casa con garanzia pubblica | LAV |
| `99105788` | `95580729` | BOCCHIALINI ILARIA | Acquisto prima casa | LAV |
| `99105913` | `95602471` | BELLODI MARCO | Acquisto con lavori | LAV |
| `99106091` | `95384502` | PASINETTI OSCAR | Acquisto seconda casa | LAV |
| `99106205` | `95250693` | CAVATORTA BRUNO | Ristrutturazione | LAV |
| `99106380` | `95336074` | GHIRARDINI ETTORE | Liquidità ipotecaria | LAV |
| `99106518` | `95463821` | SCHIRRU IGNAZIO | Ristrutturazione | LAV |
| `99106727` | `95647310` | CASSANELLO ARTURO | Ristrutturazione | LAV |
| `99106842` | `95714028` | CAVAZZONI LUCIANO | Surroga | LAV |
| `99106974` | `95270916` | MONTEFORTINO DEGLI ESPOSTI CARLO ALBERTO | Acquisto prima casa | LAV |
| `99107105` | `95719043` | FIORDALISI MATTEO | Prima casa con garanzia pubblica | LAV |
| `99107254` | `95745219` | BOSSOLASCO FEDERICO | Acquisto con lavori | LAV |
| `99107316` | `95938206` | BACIGALUPO SIMONE | Acquisto seconda casa | LAV |
| `99107650` | `95687203` | CAPRANICA STEFANIA | Ristrutturazione | LAV |
| `99107862` | `95291638` | SERRELI NICOLÒ | Acquisto prima casa | LAV |
| `99107938` | `06912384` | TRAVERSO ADRIANA | Surroga | LAV |
| `99108061` | `95318470` | GHIDINI PIERANGELO | Liquidità ipotecaria | LAV |
| `99108127` | `95427690` | PREVOSTINI NICOLA | Acquisto prima casa | LAV |
| `99108239` | `95479163` | CORNAGLIA ALBERTO | Prima casa con garanzia pubblica | LAV |
| `99108342` | `95962574` | TADDEUCCI LORENZO | Acquisto con lavori | LAV |
| `99108706` | `95187356` | RE UGO | Acquisto con lavori | LAV |

### Profilo 02 (40 pratiche)

```powershell
.\bper-emulator\run_bper_emulator.bat --profiles bper-emulator\profiles\generated-set-02.json
```

| N° pratica | NDG richiedente | Denominazione | Scenario | Stato |
| --- | --- | --- | --- | --- |
| `99210564` | `98691321` | MURA ELSA | Prima casa con Fondo di garanzia | APP |
| `99215770` | `98067035` | SCARPELLINI TERESA | Mutuo ipotecario non fondiario | ABB |
| `99216321` | `98213362` | GORI UGO | Mutuo ipotecario non fondiario | APP |
| `99219850` | `98622280` | TREVIGNANI FIORELLA | Acquisto abitazione con mutuo fondiario | LAV |
| `99224599` | `98144010` | MARVERTI PATRIZIA | Acquisto abitazione con mutuo fondiario | ABB |
| `99224610` | `98660045` | ZACCARELLI DONATELLA | Acquisto abitazione con mutuo fondiario | ABB |
| `99227546` | `98229664` | STEFANUCCI ROBERTA | Acquisto abitazione con mutuo fondiario | APP |
| `99228510` | `98032175` | STEFANUCCI PATRIZIA | Prima casa con garanzia CONSAP | ABB |
| `99229575` | `98626290` | SCARPELLINI GIANLUIGI | Acquisto abitazione con mutuo fondiario | ABB |
| `99232600` | `98239027` | LOSCHI LORENZO | Acquisto abitazione con mutuo fondiario | ABB |
| `99233539` | `98225720` | ACERBONI PIERLUIGI | Prima casa con garanzia CONSAP | LAV |
| `99233982` | `98297014` | COCCAPANI PATRIZIA | Acquisto abitazione con mutuo fondiario | APP |
| `99240024` | `98706085` | ZAMBONELLI NICOLETTA | Prima casa con garanzia CONSAP | APP |
| `99242121` | `98137330` | DIEGOLI ANNA LISA | Mutuo ipotecario non fondiario | APP |
| `99243103` | `98626532` | PIVA RITA | Acquisto abitazione con mutuo fondiario | ABB |
| `99243972` | `98180819` | GIBERTINI ENRICO | Acquisto abitazione con mutuo fondiario | LAV |
| `99245273` | `98728931` | MORIGGIA CLAUDIO | Prima casa con Fondo di garanzia | ABB |
| `99245724` | `98419699` | LA ROCCA RICCARDO | Acquisto abitazione con mutuo fondiario | ABB |
| `99245932` | `98552339` | DIEGOLI NICOLETTA | Prima casa con Fondo di garanzia | LAV |
| `99247067` | `98694562` | ACERBONI NORBERTO | Prima casa con garanzia CONSAP | ABB |
| `99247574` | `98763724` | ZANFROGNI EMILIO | Acquisto abitazione con mutuo fondiario | LAV |
| `99250833` | `98387667` | LUPI ENZO | Prima casa con garanzia CONSAP | ABB |
| `99253217` | `98663127` | GRISENDI TERESA | Prima casa con Fondo di garanzia | ABB |
| `99257088` | `98710079` | STEFANUCCI ALBERTO | Acquisto abitazione con mutuo fondiario | APP |
| `99257754` | `98360743` | DE PIETRI PAOLO | Prima casa con garanzia CONSAP | APP |
| `99260666` | `98417204` | PELLIZZARI GABRIELE | Acquisto abitazione con mutuo fondiario | LAV |
| `99266432` | `98299563` | FORGHIERI CINZIA | Acquisto abitazione con mutuo fondiario | ABB |
| `99269713` | `98488345` | POLI EVA | Acquisto abitazione con mutuo fondiario | APP |
| `99271950` | `98736136` | GOLINELLI ENRICO | Prima casa con garanzia CONSAP | ABB |
| `99272933` | `98677998` | COCCAPANI WALTER | Acquisto abitazione con mutuo fondiario | APP |
| `99273631` | `98131965` | DE PIETRI MANUELA | Acquisto abitazione con mutuo fondiario | LAV |
| `99277975` | `98700854` | BO ELIA | Prima casa con garanzia CONSAP | ABB |
| `99281366` | `98107676` | BARDELLINI ILENIA | Prima casa con garanzia CONSAP | ABB |
| `99282501` | `98088184` | RE NADIA | Prima casa con garanzia CONSAP | ABB |
| `99282604` | `98406989` | NERI LIA | Mutuo ipotecario non fondiario | APP |
| `99283985` | `98368275` | RIGHETTONI PAOLO | Prima casa con garanzia CONSAP | APP |
| `99285432` | `98278637` | SALA IVO | Prima casa con Fondo di garanzia | ABB |
| `99287063` | `98583059` | BELLELLI MIRKO | Acquisto abitazione con mutuo fondiario | ABB |
| `99287332` | `98601432` | BONACORSI RENATA | Prima casa con Fondo di garanzia | APP |
| `99297769` | `98300666` | SGARBANTI PAOLO | Prima casa con garanzia CONSAP | ABB |

## Archivio (20 pratiche)

Avvia dalla cartella del progetto per aggiungere le pratiche di addestramento e controllo.

```powershell
.\bper-emulator\run_bper_emulator.bat --include-archive
```

| N° pratica | Ruolo |
| --- | --- |
| `51185037` | addestramento |
| `51350695` | addestramento |
| `51659595` | controllo |
| `51788077` | addestramento |
| `51798191` | addestramento |
| `51849993` | addestramento |
| `51859514` | addestramento |
| `52013664` | addestramento |
| `52032077` | addestramento |
| `52062600` | addestramento |
| `52067184` | addestramento |
| `52068422` | addestramento |
| `52080223` | addestramento |
| `52080736` | addestramento |
| `52102599` | addestramento |
| `52125946` | addestramento |
| `52126316` | controllo |
| `52130861` | addestramento |
| `52135039` | addestramento |
| `52137073` | addestramento |

[Catalogo Excel](pratiche_emulatore.xlsx) · [Guida dell’emulatore](bper-emulator/README.md)
