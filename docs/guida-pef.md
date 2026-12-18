# Guida a PEF BPER: realtà di interesse e uso con l’edge-agent

Questa pagina raccoglie in un solo posto ciò che sappiamo dell’applicativo della banca e il modo di usarlo con l’edge-agent: gli applicativi, le tipologie di pratica, come la stessa pratica appare in **Nuova PEF 3.0** e in **PEF 2.0**, ogni pagina con le sue tabelle, le varianti, i passi dell’operatore e ciò che ancora non sappiamo.

La guida integra la risposta della referente del data entry (**[O]**) e la registrazione del 26/11/2026 (**[V26]**). Le istruzioni per la raccolta dei dati sono nel [capitolo 7](#7-uso-con-ledge-agent).

Per la **beta PEF** consulta i [riscontri per campo](../data/processo-mutui/riscontri-pef-beta.csv) e la [verifica delle fonti](../data/processo-mutui/README.md#verifica-interna-della-beta-pef). V12 nel registro e V26 in questa guida hanno durate e tempi diversi. Per i casi di V06 con evidenza B usa le [letture delle singole righe](../data/processo-mutui/casi-pef-beta.csv).

**Controlli della beta, dalla ricerca a Note da Richiesta**

Prima di aprire la pratica, consulta le [buone pratiche per la cattura in PEF](manuale-utente.md#21-buone-pratiche-per-la-cattura-in-pef). Il manuale spiega come disporre le finestre e quando passare alla vista successiva.

- In Elenco, posare il puntatore sul **Tipo BMB** per leggere «BPI Mutui Origination Bstore». Il testo è facoltativo in p1. Il simbolo **B** in Evidenze apre un altro testo in p3. In V04 il tipo BMB è abbinato a BM, in V06 nei tre casi C16–C18 è abbinato a B.
- In Dettaglio, leggere **Filiale relazione** nel riquadro anagrafico di p4. In `pef-022` confrontarla con la filiale della pratica. Conservare NDG, denominazione e ruolo di ogni riga anche quando due soggetti hanno lo stesso ruolo.
- In **Gestione Fidi**, la beta raccoglie i sei campi della prima linea proposta. Può essere F2 anche quando compare F1. Nella tabella **GARANZIE**, seguire la colonna **Fido** della singola garanzia. Vedi gli [esempi con due fidi e con la garanzia CONSAP](manuale-utente.md#due-fidi-nella-stessa-pratica).
- In **Note da Richiesta**, espandere il testo e inquadrare la nota intera in un solo scatto. La prima fase termina qui.

La [guida operativa al data entry](processo-operativo-data-entry.md) descrive i controlli, gli esiti e le prove video. Per seguire un incarico su più applicativi usa [Dall’incarico alla matrice dati](processo-mutui.md). Contiene dodici esercizi, i passaggi tra le applicazioni e i casi in cui lo stato della pratica differisce da quello dell’incarico. L’[atlante locale](../data/processo-mutui/indice.html) collega le pagine ai tempi dei video e al simulatore.

## Come leggere questa guida

Ogni affermazione porta la sua fonte. Una riga senza sigla viene dalla fonte dichiarata in testa alla sezione.

| Sigla | Fonte | Quanto fidarsi |
|---|---|---|
| **[A]** | Archivio reale `data/dataset`: 20 pratiche di addestramento e controllo, ottobre-novembre 2026. Le 13 pratiche di test non sono state lette per scrivere questa guida ([ADR 0027](adr/0027-ogni-pratica-ha-un-ruolo.md)). | Osservato, recente. |
| **[V]** | 42 registrazioni dell’operatore, luglio-settembre 2025 (16,8 ore). | Osservato, ma di versioni precedenti. |
| **[REG]** | [Registro dei video V01–V12](../data/recordings-index/README.md), 23 pratiche identificate da chiavi ricorrenti. | Le letture puntuali sono distinte dagli intervalli stimati. Possibile sovrapposizione con [V], evitare di sommare le numerosità. |
| **[V26]** | Registrazione del 26/11/2026 di Nuova PEF 3.0 con PEF 2.0 v1.0.1592. | Osservato su una sessione. I tempi indicano la posizione nel video. |
| **[R]** | Pagina reale salvata il 26/11/2026. | Osservato, un solo caso. |
| **[O]** | Risposta scritta e 31 schermate della referente del data entry, 27/11/2026 ([`data/fonti/2026-11-27-referente/`](../data/fonti/2026-11-27-referente/README.md)). | Schermata: osservato, recente. Dove la riga dice «dichiarato» è la sua parola, senza schermata. |
| **[E]** | Ricostruzione dell’emulatore `bper-emulator/`, fatta da archivio e video. | Fedele dove dice la fonte, inventata dove lo dichiara. |
| **[?]** | Ipotesi o dato mai osservato. | Da verificare con un operatore. |

Regole di scrittura: gli esempi sono **numeri di pratica** dell’archivio, di addestramento o di controllo; il numero porta alle schermate in `data/dataset/pratiche/<numero>/` e ai valori in [`valori.csv`](../data/dataset/valori.csv), dove si trovano cliente, NDG e importi. Nomi, NDG, importi e testi di nota non si ricopiano qui.

**Immagini.** Sono ritagli di schermate reali in [`img/guida-pef/`](img/guida-pef/), con nomi, NDG, importi, numeri di rapporto, testi di nota e nomi del personale coperti da un riquadro grigio. La didascalia dice la pratica e la fonte; l’originale non modificato è nell’archivio o in `data/fonti` ([capitolo 10](#10-fonti-e-verifiche)).

## Indice

1. [Quadro d’insieme](#1-quadro-dinsieme)
   - [1.1 Gli applicativi](#11-gli-applicativi)
   - [1.2 Mappa della navigazione](#12-mappa-della-navigazione)
   - [1.3 Cosa si estrae](#13-cosa-si-estrae)
2. [La pratica](#2-la-pratica)
   - [2.1 Identità: numero pratica, NDG, ABI](#21-identità-numero-pratica-ndg-abi)
   - [2.2 Tipologie di pratica](#22-tipologie-di-pratica)
   - [2.3 Stato](#23-stato)
   - [2.4 Fase](#24-fase)
   - [2.5 Evidenze](#25-evidenze)
   - [2.6 Soggetti e ruoli](#26-soggetti-e-ruoli)
   - [2.7 Fidi e garanzie](#27-fidi-e-garanzie)
   - [2.8 Cosa cambia nell’interfaccia secondo il tipo](#28-cosa-cambia-nellinterfaccia-secondo-il-tipo)
   - [2.9 Pratiche di esempio](#29-pratiche-di-esempio)
3. [Nuova PEF 3.0, pagina per pagina](#3-nuova-pef-30-pagina-per-pagina)
   - [3.1 Home](#31-home)
   - [3.2 Ricerca Pratica](#32-ricerca-pratica)
   - [3.3 Elenco Pratiche](#33-elenco-pratiche)
   - [3.4 Schede in alto e finestre](#34-schede-in-alto-e-finestre)
4. [PEF 2.0, pagina per pagina](#4-pef-20-pagina-per-pagina)
   - [4.1 Cornice e testata](#41-cornice-e-testata)
   - [4.2 Navigatore](#42-navigatore)
   - [4.3 Elenco Soggetti](#43-elenco-soggetti)
   - [4.4 Gestione Fidi e Garanzie](#44-gestione-fidi-e-garanzie)
   - [4.5 Note da Richiesta](#45-note-da-richiesta)
   - [4.6 Altre pagine](#46-altre-pagine)
5. [Scheda Privati](#5-scheda-privati)
   - [5.1 Sezioni e campi](#51-sezioni-e-campi)
   - [5.2 Valori che cambiano con il cliente](#52-valori-che-cambiano-con-il-cliente)
   - [5.3 La Scheda dentro PEF](#53-la-scheda-dentro-pef)
6. [La stessa pratica in PEF 3.0 e in PEF 2.0](#6-la-stessa-pratica-in-pef-30-e-in-pef-20)
7. [Uso con l’edge-agent](#7-uso-con-ledge-agent)
   - [7.1 Dalla ricerca alle note](#71-dalla-ricerca-alle-note)
   - [7.2 Scheda Privati e verifica dei 45 campi](#72-scheda-privati-e-verifica-dei-45-campi)
   - [7.3 Quale pagina aprire adesso](#73-quale-pagina-aprire-adesso)
   - [7.4 Visualizza Pratica o Avvia Lavorazione](#74-visualizza-pratica-o-avvia-lavorazione)
8. [Varianti e casi particolari](#8-varianti-e-casi-particolari)
   - [8.1 Scarti da colmare nel simulatore e nel grabber](#81-scarti-da-colmare-nel-simulatore-e-nel-grabber)
9. [Cosa non sappiamo](#9-cosa-non-sappiamo)
10. [Fonti e verifiche](#10-fonti-e-verifiche)

---

## 1. Quadro d’insieme

### 1.1 Gli applicativi

| Applicativo | Cos’è | Stato | Cosa ci interessa |
|---|---|---|---|
| **Nuova PEF 3.0** | La cornice attuale con Home, Ricerca Pratica, Elenco Pratiche e le schede in alto. | In uso **[A][V][V26]** | Viste 1-3, dedicate alla riga della pratica. |
| **PEF 2.0 dentro PEF 3.0** | Le pagine di dettaglio della pratica, aperte nella scheda «PEF 2.0 - Pratica». Versioni viste: v1.0.1549-1558 **[V]**, v1.0.159x **[R]**, v1.0.1592 **[V26][O]**. | In uso **[A][V][R][V26]** | Viste 4-9, dedicate a soggetti, fidi, garanzie e note. |
| **PEF 2.0 da sola** | «PEF - Gruppo BPER», con il proprio elenco «CRUSCOTTO PRATICHE». | **Dismessa** **[V]** | Niente da riprodurre. Le sue pagine di dettaglio sono le stesse di oggi, in versioni precedenti: servono come prova. |
| **Scheda Privati** | Applicativo separato, una pagina per cliente. Si apre da BSpace, non da PEF **[O]**. | In uso **[A][V]**; non dagli operatori della fase Checklist (dichiarato **[O]**, [capitolo 5](#5-scheda-privati)) | 13 campi su 45, **facoltativi**: in fase Checklist la Scheda non si apre ([capitolo 5](#5-scheda-privati)). |
| **BSpace** | La pagina principale dell’applicativo della banca. «Le mie procedure» elenca, fra le altre, PEF 3.0 - Pratica Elettronica di Fido, Scheda Privati, Scheda Immobili, GEP - Gestione Perizie, Visure Catastali **[O][V26]**. | In uso **[O][V26]** | Il punto da cui si entra in PEF e nella Scheda Privati, ciascuna con il proprio collegamento. |
| **Q-Task** e Gestione Documentale | Incarico, persone, beni, dati aggiuntivi, note, documenti e matrice | **[V][REG]** | La lavorazione comprende questi passaggi. Lo scatto automatico resta circoscritto alle viste PEF del catalogo. Confrontare nota, datore e importi con la fonte. |
| **BSpace**, DeskWorkflow / PriceLab, Excel, OneDrive e strumenti di consultazione | Accesso alle procedure, condizioni e controlli | **[REG]** | Verificare chiave proposta, canale e decorrenza. Un foglio di lavoro estraneo può avere la stessa interfaccia. |
| **FICS**, GEP, Scheda Immobile | Finanziamento, perizie, immobile | **[V]** e [schermate storiche](../processes/bper-p1/transizioni/) | Nei video **[REG]** compare il numero FICS. La sequenza 5250 è ricostruita dalle schermate storiche. |

![BSpace, Le mie procedure](img/guida-pef/bspace-procedure.png)

*BSpace, «Le mie procedure»: PEF 3.0 e Scheda Privati sono due voci dello stesso elenco. **[O]**, immagine a bassa risoluzione.*

A 16:44.867 si vede il dettaglio di PEF 2.0 in una scheda dedicata del browser. Da lì l’operatore continua a navigare fra Soggetti, Fidi e Note della stessa pratica **[V26]**.

### 1.2 Mappa della navigazione

```mermaid
flowchart TD
    B["BSpace · Le mie procedure"] --> H
    B --> SP["Scheda Privati"]
    H["Home"] --> R["Ricerca Pratica"]
    R --> L["Elenco Pratiche · vista 1"]
    L <-->|scorri la tabella| C["Colonne estese · 2"]
    C <-->|punta o lascia il codice| E["Tooltip Evidenze · 3"]
    L <-->|menu ⋮ della riga o schede aperte| P["PEF 2.0 · pratica"]
    P --> S["Elenco Soggetti · 4"]
    P --> F["Gestione Fidi e Garanzie · 5"]
    F <-->|punta o lascia una descrizione| T["Tooltip Fidi o Garanzie · 6, 7, 8"]
    F <-->|cambia scheda interna| N["Note da Richiesta · 9"]
```

Quattro livelli di navigazione, dal più esterno al più interno:

1. le **schede in alto** di PEF 3.0 cambiano fra ricerca, elenco e pratiche aperte;
2. il **Navigatore** di PEF 2.0 sceglie il passo della pratica;
3. le **schede sopra le tabelle** cambiano il contenuto dentro il passo;
4. **scorrimento e puntatore** cambiano ciò che è leggibile nella stessa pagina.

### 1.3 Cosa si estrae

45 campi, da cinque pagine sorgenti. I nomi esatti sono in [`field_definitions.py`](../src/extraction/field_definitions.py); il significato dei termini è nel [glossario](11-glossary.md).

| Pagina sorgente | Applicativo | Campi | Quali |
|---|---|---|---|
| Elenco Pratiche | PEF 3.0 | 9 | NDG, denominazione, Tipo, Stato, Fase, Creazione, Evidenze, tooltip Evidenze B, Filiale relazione |
| Elenco Soggetti | PEF 2.0 | 12 | NDG, denominazione e ruolo delle prime quattro righe |
| Gestione Fidi e Garanzie | PEF 2.0 | 10 | sei campi del primo fido, quattro tooltip di descrizione |
| Note da Richiesta | PEF 2.0 | 1 | nota della richiesta |
| Scheda Privati | Scheda Privati | 13 | redditi, datore di lavoro, nucleo, note, ultima validazione. Facoltativi: vuoti nella fase Checklist |

---

## 2. La pratica

### 2.1 Identità: numero pratica, NDG, ABI

- Il **numero pratica** identifica il fascicolo. È nella colonna **N°** dell’elenco e nella testata del dettaglio.
- L’**NDG** identifica il cliente. Lo stesso NDG può avere più pratiche: restano righe distinte.
- L’**ABI** identifica la banca del gruppo; in tutto il materiale è quello di BPER.
- In una cointestazione la testata porta l’NDG della cointestazione, la Scheda Privati quello del singolo titolare.
- Nella Scheda Privati l’NDG ha uno zero iniziale che in PEF manca: `normalize_ndg()` li unifica ([ADR 0054](adr/0054-valutazione-vlm-identificativi-ed-esiti.md)).
- L’NDG del **Fondo di garanzia per la prima casa** compare come garante in molte pratiche: è un’istituzione, non un’identità ([ADR 0027](adr/0027-ogni-pratica-ha-un-ruolo.md)).

### 2.2 Tipologie di pratica

**[REG]** Distinguere il codice di origine della pratica dalla sua finalità e dalla modalità di erogazione. Una prima casa CONSAP può richiedere il controllo di un mediatore. Una surroga richiede i dati originari del finanziamento. Nei lavori a SAL distinguere valore attuale, valore a lavori ultimati e prima erogazione. La [classificazione per assi](processo-mutui.md#1-identificare-la-tipologia-su-più-assi) dà gli esempi e i limiti di copertura.

Il tipo si legge in due forme. In **PEF 3.0** è un **codice di tre lettere** nella colonna Tipo dell’elenco; puntandolo compare il nome del prodotto. In **PEF 2.0** è il **Tipo Pratica per esteso** nella testata.

| Codice in elenco (PEF 3.0) | Tooltip sul codice | Tipo Pratica in testata (PEF 2.0) | Evidenze sulla stessa riga | Pratiche **[A]** | Emulatore |
|---|---|---|---|---|---|
| **BMB** | «BPI Mutui Origination Bstore» **[A][V]** | «BPI Mutui» | B, B V, BC | 11 | sì |
| **BMB** | «BPI Mutui Origination Bstore» **[A]** | «BPI Mutui / Med. Creditizi» | BM | 1 | sì |
| **BMS** | «BPI Mutui Standard» **[A][V]** | «BPI Mutui» | nessuna | 2 | sì |
| **BMM** | «BPI Mutui Mediatori Creditizi» **[O]** (52067184) | «BPI Mutui / Med. Creditizi» | nessuna | 3 | sì |
| **BMI** | — | — | — | 0; tre fotogrammi di un video **[V]** | no |

I numeri di pratica di ogni riga sono in [2.9](#29-pratiche-di-esempio).

![Filtro della colonna Tipo](img/guida-pef/filtro-tipo.png)

*Il filtro della colonna Tipo elenca 14 tipi di pratica, per nome. **[O]***

![Tooltip del codice BMM](img/guida-pef/tooltip-tipo-bmm.png)

![Tooltip del codice BMB](img/guida-pef/tooltip-tipo-bmb.png) ![Tooltip del codice BMS](img/guida-pef/tooltip-tipo-bms.png)

*Il puntatore su BMM (52067184) **[O]**, su BMB (52062600) e su BMS (52068422) **[A]**.*

Cosa se ne ricava:

- **I tipi di pratica di PEF sono 14** **[O]**, nell’ordine del filtro: Nuova/Modifica, PEF Fuori Filiale, **BPI Mutui Standard**, **BPI Mutui Origination Bstore**, **BPI Mutui Mediatori Creditizi**, PEF Leasing, Credito Strutturato (PECS), Credit Lombard, Rinnovo Rating/Override, Rating Review, PEF a Banche, Carte di Credito Privati, Digital Imprese, Digital Business. Il filtro mostra i nomi, non i codici: il codice a tre lettere degli altri undici tipi non è noto **[?]**.
- Tutte le pratiche osservate sono **mutui a privati**, dei tre tipi «BPI Mutui». In testata compaiono solo due valori, «BPI Mutui» e «BPI Mutui / Med. Creditizi», anche in 16,8 ore di video **[A][V]**.
- Il tipo ha quindi **due assi**: il **canale d’ingresso**, che si legge nel codice dell’elenco (Bstore oppure no), e la presenza di un **mediatore creditizio**, che si legge in testata.
- Ogni pratica con un’evidenza che inizia per **B** mostra il codice **BMB** **[A]**. Senza evidenza il codice è BMS o BMM.
- Il codice è composto così: **B**PI **M**utui + **B**store, **S**tandard, **M**ediatori. I tre tooltip lo confermano **[A][O]**; resta una lettura nostra, non un documento della banca.
- BMB con «Med. Creditizi» in testata ha l’evidenza **BM**: una pratica Bstore arrivata da un mediatore **[A]**, un solo caso.
- **BMI** è stato letto in una sola registrazione, su una riga in stato APP. Fra i 14 tipi non c’è un quarto «BPI Mutui»: è più probabile un errore di lettura di BMM che un altro codice **[?]**.
- Il database predefinito dell’emulatore ha 77 pratiche: 64 inventate, che usano BMB, BMS, BMM e l’evidenza BM, e 13 con chiave `tip-01`…`tip-13`, una per tipologia osservata, cioè per combinazione di codice, evidenze, stato e fase vista nelle pratiche di addestramento e controllo (`tests/test_bper_typologies.py` ne dà le fonti). Il segnaposto BPS («BPI Privati Standard»), che non è fra i 14 tipi **[O]**, è stato tolto il 28/11/2026 **[E]**.
- Il tooltip del Tipo è un campo estratto solo per BMB (`tooltip_descrizione_bmb`); quello di BMS è visibile in due schermate dell’archivio ma non è un campo.
- Le pratiche sintetiche hanno in più uno **scenario** (acquisto prima casa, surroga, ristrutturazione, seconda casa): è un’invenzione dell’emulatore per variare fidi e note **[E]**, non un tipo di PEF.

### 2.3 Stato

Colonna **Stato** dell’elenco, solo in PEF 3.0.

| Codice | Etichetta nel filtro Stato | Fonte |
|---|---|---|
| LAV | In Lavorazione | **[A][V][O]** |
| ATT | In Attesa | codice **[V]**, etichetta **[O]** |
| SOS, SOSP | Sospesa | SOS in V05 46:46.875 **[REG]**, SOSP **[V]**, etichetta **[O]**. Conservare il testo letto. |
| RESP | Respinta | etichetta **[V][O]**, codice **[?]** |
| APP | Approvata | codice **[A][V]**, etichetta **[O]**; l’abbinamento è per nome (APP sono le prime lettere di Approvata): nessuna schermata mostra codice ed etichetta insieme |
| ABB | Abbandonata | **[A][V][O]** |

Il filtro «Stato di lavorazione della Pratica» mostra sei voci nella versione documentata **[O]**. In V08 la stessa pratica passa da ATT a LAV con fase IST. In V06 una ABB in PEF può ancora risultare in Attesa delibera in Q-Task **[REG]**. Vedi [cambi di stato e riscontri](processo-mutui.md#2-grafo-e-cambi-di-stato).

![Filtro della colonna Stato](img/guida-pef/filtro-stato.png)

*Il filtro della colonna Stato. **[O]***

Il codice **ABB** è seguito da un fumetto nelle quattro righe esaminate da vicino **[A][O]**. Nella registrazione il tooltip del fumetto mostra il motivo di abbandono distinto dal tooltip del codice **ABB** (07:12–07:20) **[V26]**. L’emulatore usa un motivo fittizio per le pratiche sintetiche **[E]**.

### 2.4 Fase

Colonna **Fase** dell’elenco in PEF 3.0; in PEF 2.0 corrisponde al gruppo del Navigatore a cui la pratica è arrivata.

Le fasi sono **nove**, nell’ordine del filtro «Fase in cui è la Pratica» **[O]**. Di tre non abbiamo né il codice né un gruppo del Navigatore.

| Fase nel filtro | Codice | Gruppo del Navigatore | Fonte del codice |
|---|---|---|---|
| Verifica Preliminare | VEP | Verifica Preliminare | **[A]** |
| Richiesta | RIC | Richiesta (solo nelle pratiche non Bstore) | **[E]** |
| Preistruttoria | non noto | mai visto | **[?]** |
| Istruttoria | IST | Istruttoria | **[A]** |
| Proposta | PRO | Proposta | **[A]** |
| Valutazione | non noto | mai visto | **[?]** |
| Parere | PAR | Parere | **[E]** |
| Delibera | DEL | Delibera | **[A]** |
| Completamento | non noto | mai visto | **[?]** |

![Filtro della colonna Fase](img/guida-pef/filtro-fase.png)

*Il filtro della colonna Fase. **[O]***

In molte righe dell’archivio la Fase è vuota o fuori vista: nessuna delle sette righe APP ne ha una trascritta **[A]**.

### 2.5 Evidenze

Colonna **Evidenze**, l’ultima dell’elenco: si raggiunge scorrendo a destra.

La cella è una **fila di segni**, lettere e icone. Ogni segno è un’evidenza a sé e ha il **suo** tooltip **[O]**.

| Segno | Tooltip e voce della legenda | Fonte |
|---|---|---|
| **B** | «Origination BSTORE» (campo `tooltip_evidenze_b`) | **[A][O]** |
| **BM** | «Origination BSTORE Mediatori»: Bstore con mediatore | codice **[A]**, tooltip **[O]** (52126316) |
| **BC** | «Origination BSTORE Comparatori». È **un solo codice**, non B seguito da C | codice **[A]**, tooltip **[O]** (52080736) |
| **V** | «Prodotto Voucher». È un segno separato: «B V» sono due evidenze, B e V | codice **[A]**, tooltip **[O]** (52130861) |
| graffetta grigia | «Allegati generici». In 17 righe su 18: manca solo nella pratica in Verifica Preliminare. Nella registrazione apre la finestra Allegati. | **[O]** legenda, **[A][V26]** |
| fumetto rosa | «Nota Commerciale in delibera» oppure «Note in Delibera»: la legenda li disegna uguali, quale dei due sia nella cella non si distingue. Solo sulle righe APP (6 su 7) | **[O]** legenda, **[A]**, **[?]** |
| rombo | «Pratica restituita». In 4 righe su 18, senza legame con lo stato: tra B (o BC) e V | **[O]** legenda, **[A]** |
| freccia ad anello | «Restituita da Bstore». Sulle righe con B o BC oltre la Verifica Preliminare: 6 su 6 lavorate o approvate, 3 su 5 abbandonate; mai con BM né senza codice | **[O]** legenda, **[A]** |
| P rosa cerchiata | «Segmento Rischio Privati». Dove c’è la casella (APP, LAV in Proposta o Delibera) e sulla pratica abbandonata con il rombo: 10 righe su 10, nessun’altra | **[O]** legenda, **[A]** |
| vuoto | nessun codice che inizia per B: pratica non Bstore | **[A]** |

![Tooltip di BM](img/guida-pef/tooltip-evidenze-bm.png) ![Tooltip di V](img/guida-pef/tooltip-evidenze-v.png)

![Tooltip di BC](img/guida-pef/tooltip-evidenze-bc.png) ![Tooltip di B](img/guida-pef/tooltip-evidenze-b.png)

*I quattro tooltip: BM (52126316), V (52130861), BC (52080736) **[O]** e B (51350695, vista 3) **[A]**.*

Il collegamento **Legenda Icone**, sopra la tabella, apre una finestra con **53 voci** **[O]**:

![Legenda Icone](img/guida-pef/legenda-icone.png)

*La legenda in cinque scorrimenti; le righe di confine si ripetono. **[O]***

Il filtro della colonna Evidenze, «Evidenze Pratica», ne elenca **56** **[O]**: le 53 della legenda più tre che una legenda non hanno, «Pratiche in giacenza da meno di 2 giorni», «in linea con le tempistiche» e «in giacenza da più di 2 giorni» **(Mutui Casa Privati)**.

![Filtro della colonna Evidenze](img/guida-pef/filtro-evidenze.png)

*Il filtro della colonna Evidenze in quattro scorrimenti. **[O]***

Da ricordare per chi legge la cella:

- due voci diverse hanno la lettera **B**: «Origination BSTORE» e «Canale Chiamante BStore». Nelle schermate dell’archivio con il tooltip di B aperto il testo è sempre il primo **[A]**;
- la legenda ha anche **C** («Pratica in Convenzione») e **FC** («Pratica fuori Convenzione»), che non c’entrano con BC;
- il riquadro verde **2.0** in fondo alla cella indica che la pratica è stata creata in PEF 2.0. La dicitura compare al passaggio del puntatore (07:52) **[V26]**;
- in alcune pratiche la testata di PEF 2.0 mostra un’etichetta **«Evidenze:»** con un’icona ([4.1](#41-cornice-e-testata)).

### 2.6 Soggetti e ruoli

Ruoli osservati in Elenco Soggetti **[A]**, come appaiono a video:

| Ruolo | Dove |
|---|---|
| Richiedente | sempre la prima riga |
| Nuovo Garante/nuovo Datore Di Pegno (anche «…Datore di Pegno») | righe 2-4; spesso è il Fondo di garanzia |
| Cointestazione | righe 3-4 |
| Cointestato | riga 4 nell’archivio **[A]**. In V10 a 00:01:20.000 compare sia in riga 3 sia in riga 4 **[REG]**. |

Le schermate osservate mostrano da uno a quattro soggetti. Conservare separatamente tutte le righe anche se due riportano lo stesso ruolo. In V01 a 00:02:06.000 la terza riga riporta «Cointestazione», mentre in V10 a 00:01:20.000 riporta «Cointestato» **[REG]**.

### 2.7 Fidi e garanzie

Descrizioni del primo fido **[A]**, come appaiono in tabella: «M.FOND.PRIVATI», «M.CONSAP >=80%» (anche «M.CONSAP >80»), «M.F. PF FONDO», «M.I.PF NO FOND». La cella è abbreviata: il testo completo è nel tooltip.

| Descrizione in tabella | Tooltip | Campo |
|---|---|---|
| M.CONSAP >=80% (fido) | «340176 - MUTUO FOND PRIV CONSAP >=80%» | `tooltip_descrizione_m_consap` |
| CONSAP DR BIS (garanzia) | «457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS» | `tooltip_descrizione_consap_dr_bis` |
| IPOTECA I GR. (garanzia) | «55-IPOTECA DI PRIMO GRADO» | `tooltip_descrizione_ipoteca` |

![Tooltip del fido](img/guida-pef/tooltip-fido-m-consap.png)

![Tooltip della garanzia CONSAP DR BIS](img/guida-pef/tooltip-garanzia-consap-dr-bis.png)

![Tooltip della garanzia ipotecaria](img/guida-pef/tooltip-garanzia-ipoteca.png)

*I tre tooltip della pratica di riferimento 51350695, viste 6, 7 e 8. Il garante della prima riga è il Fondo di garanzia. **[A]***

**Tipo Op.** osservati: «In Lavoraz.», «Nuova Finanza» per i fidi; «Nuova», «Nuova / In Lavoraz.» per le garanzie **[A][O]**. Fra le garanzie si è vista anche la descrizione «FID LIM INATTO» (51185037) **[O]**, senza un campo. Una pratica può avere una o due garanzie, in qualunque ordine; la garanzia si riconosce dal testo, non dalla riga.

### 2.8 Cosa cambia nell’interfaccia secondo il tipo

Confronto su 18 pratiche di addestramento e controllo con almeno una pagina di dettaglio: 11 **Bstore** (codice BMB o evidenza B), 5 **non Bstore** (3 BMM, 2 BMS), 2 con il codice non leggibile. «n/m» = pratiche in cui l’elemento compare su quelle del gruppo.

| Elemento dell’interfaccia | Pagina | Bstore (BMB) | Non Bstore (BMS, BMM) | Cosa segue |
|---|---|---|---|---|
| Codice **Tipo** e tooltip | Elenco (PEF 3.0) | BMB · «BPI Mutui Origination Bstore» | BMS · «BPI Mutui Standard»; BMM · «BPI Mutui Mediatori Creditizi» | il canale |
| **Evidenze** | Elenco (PEF 3.0) | sempre un codice che inizia per B | sempre vuote | il canale |
| Gruppo **Richiesta** nel Navigatore | PEF 2.0 | 0/11 | 4/5 | il canale |
| Voce **Modulistica** in Funzioni | PEF 2.0 | 0/11 | 5/5 | il canale |
| Pulsante **Aggiungi Fido** e casella **Revisione dei Fidi a Revoca**, sotto i fidi | Gestione Fidi e Garanzie | 0/11 | 5/5 | il canale |
| Pulsante **Aggiungi Omnibus**, sotto le garanzie | Gestione Fidi e Garanzie | 0/11 | 5/5 | il canale |
| **Modello della nota** (Numero Finanziamento FICS, Codice immobile, IMPORTO PER PRIMA CASA, PRE-VENDITA) | Note da Richiesta | 10/10 | 0/5 (una cita solo il numero FICS) | il canale |
| Nota in **testo libero** | Note da Richiesta | sotto il modello | tutta la nota | il canale |
| **Tipo Pratica** in testata | PEF 2.0 | «BPI Mutui»; «… / Med. Creditizi» con evidenza BM | «BPI Mutui» (BMS); «… / Med. Creditizi» (BMM) | il mediatore |
| Parola «mediatore» nella nota | Note da Richiesta | 2/10, una con evidenza BM | BMM 1/3 | testo libero, non affidabile |
| Colonne di FIDI e GARANZIE, totali | Gestione Fidi e Garanzie | uguali | uguali | nulla |
| Colonne di Elenco Soggetti | Elenco Soggetti | uguali | uguali | il gruppo del Navigatore ([4.3](#43-elenco-soggetti)) |
| Colonne, filtri e pulsanti dell’Elenco Pratiche | Elenco (PEF 3.0) | uguali | uguali | nulla |
| Voci Parere, Delibera, Analisi Soggetti, Situazione Banche, Dati Riepilogo | Navigatore | variabili | variabili | la fase raggiunta |
| Etichetta «Evidenze:» in testata | PEF 2.0 | 1/11 | 1/5 | non noto **[?]** |
| Fondo di garanzia fra i soggetti, fido M.CONSAP, garanzia CONSAP DR BIS | Soggetti, Fidi | presenti | presenti | il prodotto, non il canale |

Lettura **[?]**: una pratica Bstore arriva con richiesta, fidi e nota già compilati dal BStore, quindi non ha la fase Richiesta né i pulsanti per aggiungere fidi; una pratica standard o da mediatore nasce in PEF e li ha. È coerente con tutte le 16 pratiche con codice noto, ma resta una deduzione.

**Conferma dai video [V].** Nelle registrazioni la stessa regola vale su altre 18 pratiche, riconosciute dal modello della nota: le 10 senza modello (codici BMS e BMM) mostrano «Aggiungi Fido» o «Aggiungi Omnibus» in ogni fotogramma di Gestione Fidi e Garanzie e la voce Modulistica; le 8 con il modello (codice BMB) mai. In entrambi i gruppi il fido è «In Lavoraz.»: la differenza segue il canale, non la modalità di lavorazione. In tutto 15 pratiche contro 19, senza eccezioni.

Una cautela: il gruppo **Richiesta** manca in una pratica non Bstore su cinque (52067184), che ha comunque pulsanti e Modulistica.

**Conferma del 27/11/2026 [O].** Le schermate chieste apposta alla referente, a pagina intera, mostrano Richiesta, Modulistica, «Aggiungi Fido», «Revisione dei Fidi a Revoca» e «Aggiungi Omnibus» in una pratica standard (52068422) e in una da mediatore (51185037), tutte e due in visualizzazione, con i pulsanti grigi.

![Gestione Fidi e Garanzie, pratica standard in visualizzazione](img/guida-pef/gestione-fidi-non-bstore.png)

*Non Bstore, in visualizzazione: pratica 52068422 (BMS). Gruppo Richiesta, Modulistica, «Aggiungi Fido» e «Aggiungi Omnibus», pulsanti grigi, spunte nel Navigatore. **[O]***

![Gestione Fidi e Garanzie, pratica Bstore in lavorazione](img/guida-pef/gestione-fidi-bstore-lavorazione.png)

*Bstore, in lavorazione: pratica di riferimento 51350695 (vista 5). Nessun gruppo Richiesta, nessun pulsante sotto le tabelle, «Refresh» attivi, matite nel Navigatore. **[A]***

### 2.9 Pratiche di esempio

Per esercitarsi usare i [dodici casi completi](processo-mutui.md#4-esempi-completi-per-esercitarsi) con capitale, durata, documenti, condizioni ed esito da rileggere. Sono casi sintetici del simulatore, replicati in quattro serie indipendenti.

La tabella storica seguente usa solo pratiche di addestramento e controllo. Ogni numero ha la sua cartella in `data/dataset/pratiche/`.

| Caso | Numeri di pratica | Cosa guardare |
|---|---|---|
| Bstore, evidenza B | 51659595, 51849993, 52062600, 52080223, 52137073 | codice BMB, nota con il modello; 52062600 ha anche la Scheda Privati |
| Bstore, evidenza B V | 51788077, 52130861 | 51788077 mostra «Evidenze:» in testata |
| Bstore, evidenza BC | 52080736, 52102599 | 52102599 mostra «Dest. nuova privacy» in testata |
| Bstore con mediatore, evidenza BM | 52126316 | BMB in elenco, «BPI Mutui / Med. Creditizi» in testata |
| Standard | 52068422, 52135039 | codice BMS, tooltip «BPI Mutui Standard», gruppo Richiesta, Aggiungi Fido, Modulistica |
| Mediatore creditizio | 51185037, 52067184, 52125946 | codice BMM, «… / Med. Creditizi» in testata; 51185037 ha Note alla Restituzione e «Evidenze:» |
| Pratica di riferimento | 51350695 | le nove viste; evidenza B, fido M.CONSAP, due garanzie, Fondo di garanzia |
| Elenco Soggetti a dieci colonne | 52032077 | colonne CR, aperto da Istruttoria |
| Fondo di garanzia fra i soggetti | 51350695, 52032077, 52067184, 52068422, 52125946, 52137073 | garante istituzionale |
| Solo elenco | 51798191, 51859514 | righe BMB senza pagine di dettaglio |

---

## 3. Nuova PEF 3.0, pagina per pagina

### 3.1 Home

All’apertura, il pannello **Cruscotto Pratiche** contiene i menu **Provenienza** e **ODL** e sei filtri rapidi nell’ordine **Credito Intenzionale**, **Delibera Automatica**, **Delibera Semplificata**, **Restituite**, **In Attesa** e **Sospese**. **Riepilogo Richiesta Stampe** è accanto a **Ricerca**, che porta a Ricerca Pratica. I segnaposto del caricamento lasciano spazio ai grafici ad anello **Da lavorare** e **Lavorate**. Il secondo ha un selettore impostato su **Ultimo mese** nella sessione registrata (00:15–00:25) **[V26]**. Nei video del 2025 si vedono cinque filtri rapidi **[V]**.

### 3.2 Ricerca Pratica

Il modulo permette di cercare per ABI, NDG, numero pratica, matricola e nome dell’operatore, Stato (più valori), Evidenze, Tipo, Provenienza e Fase **[V][V26]**. Nei video del 2025 si compila l’NDG o il numero pratica e si conferma con Invio. Il modulo resta grigio per circa un secondo e mezzo, poi compare l’elenco **[V]**.

A 01:25 la **Ricerca avanzata** mostra anche due intervalli **Da/A**, per **Data creazione** e **Data abbandono / delibera**, e il selettore **Archivio**, impostato su **Archivio Corrente (Ultimi 36 mesi)**. In fondo ci sono **Chiudi Ricerca Avanzata**, **Pulisci** e **Cerca** **[V26]**. Nella stessa sessione si vedono la linguetta **Unità Organizzativa** e il comando **Ricerca Anagrafica** accanto all’NDG (01:20). Il contenuto delle due viste resta da verificare **[?]**.

### 3.3 Elenco Pratiche

La tabella dei risultati, viste 1-3 **[A][V]**.

A 07:30, sotto la tabella e i pulsanti **Esporta in Excel** e **Richiedi Stampe**, compare **Pratiche in attesa lavorazione in BStore**. Ha una propria tabella, un contatore a zero e la scritta «Nessun risultato» **[V26]**.

| Aspetto | Com’è |
|---|---|
| Colonne, nell’ordine | casella, ABI, NDG, Denom., N°, Tipo, Importo €, Stato, Fase, Creazione, Data Ass./Del., Assegnata, Dest., Delib., D.R., Area, Filiale, Evidenze, menu ⋮ |
| Filtri | icona di filtro su ABI, Tipo, Stato, Fase, D.R., Area, Filiale, Evidenze. L’icona apre la finestra **«Applicazione Filtro»**: un elenco di caselle, «Seleziona Tutti», «Deseleziona Tutti», «APPLICA FILTRO» **[O]**. Tipo ha 14 voci, Stato 6, Fase 9, Evidenze 56 ([2.2](#22-tipologie-di-pratica)-[2.5](#25-evidenze)); gli altri quattro non sono stati aperti |
| Scorrimento | orizzontale, con la barra **della tabella**; ABI, NDG e Denom. restano fissi per parte della corsa |
| Larghezze | ogni colonna segue il contenuto; nulla si allarga con la finestra |
| Denominazione | un nome lungo è tagliato con i puntini |
| Casella | alcune righe hanno una casella di selezione a inizio riga, che sposta le colonne di 30 px. Serve a **RICHIEDI STAMPE**; quali righe l’abbiano è descritto sotto |
| Tooltip | sul codice **Tipo** (nome del tipo), su **ogni segno** della cella Evidenze ([2.5](#25-evidenze)) **[O]**. In due schermate compare anche «Assegnata a» nella colonna Assegnata: se appartenga all’intestazione o alla cella, vuota in quella riga, non si vede **[?]** |
| Legenda Icone | collegamento sopra la tabella: apre una finestra con 53 voci ([2.5](#25-evidenze)) **[O]** |
| Menu ⋮ | Le voci disponibili variano. Nel menu a sei voci compaiono Avvia Lavorazione, Visualizza Pratica, Monitoraggio Pratica, Sospendi, **Assegna** e Abbandona **[O]**. La riga ABB registrata mostra Visualizza Pratica e Monitoraggio Pratica **[V26]**. |
| Sotto la tabella | **ESPORTA IN EXCEL** e **RICHIEDI STAMPE**; poi la coda BStore, con una barra di scorrimento propria |

Attenzione a due date: **Creazione** è il campo; **Data Ass./Del.** è la data di assegnazione, un’altra cosa.

![Colonne estese](img/guida-pef/colonne-estese.png)

*Vista 2, pratica 51350695: scorrendo, ABI, NDG e Denom. restano fissi e coprono le colonne che passano sotto; Evidenze resta a destra. **[A]***

**Le voci del menu ⋮.** I video del 2025 ne mostrano cinque **[V]**. L’immagine allegata dalla referente ne ha sei, con «Assegna» fra Sospendi e Abbandona **[O]**. Il menu con due voci per **ABB** è visibile a 08:28.067 ed è riprodotto nell’emulatore **[V26][E]**.

![Menu della riga](img/guida-pef/menu-riga.png)

*Il menu ⋮ con sei voci. **[O]***

Cosa fa ogni voce, come la descrive la referente (dichiarato **[O]**):

| Voce | Cosa fa |
|---|---|
| Visualizza Pratica | apre la pratica senza poterla modificare. È l’unica possibile quando la pratica è in gestione alla banca |
| Monitoraggio Pratica | mostra le principali attività eseguite |
| Sospendi | mette la pratica in attesa di chiarimenti o documenti |
| Avvia Lavorazione | apre la pratica in modifica e **la assegna alla matricola di chi la apre** |
| Riavvia | per una pratica sospesa, prima di «Avvia Lavorazione». Non è nell’immagine: compare, si presume, solo sulle righe sospese **[?]** |
| Assegna | solo per gli utenti autorizzati |

**Allegati.** La graffetta nella colonna Evidenze apre una finestra **Allegati** sopra l’elenco. Dopo il caricamento, i documenti si vedono per soggetto, con intestazioni **Categoria**, **Tipologia**, **Descrizione** e **Data acquisizione**. La finestra scorre per mostrare altre categorie e controparti (07:59.933–08:10.700) **[V26]**.

**La casella e RICHIEDI STAMPE.** La casella seleziona la pratica per la **stampa in PDF** della PEF (dichiarato **[O]**). Con una riga spuntata il pulsante RICHIEDI STAMPE è pieno; senza, è grigio **[O]**.

![Riga con la casella spuntata](img/guida-pef/casella-richiedi-stampe.png)

*Pratica 51859514: casella spuntata, RICHIEDI STAMPE attivo. **[O]***

Quali righe hanno la casella, nelle 18 pratiche di addestramento e controllo **[A]**:

| Stato | Fase | Righe | Casella |
|---|---|---|---|
| APP | vuota | 7 | 7 su 7 |
| LAV | PRO o DEL | 2 (52068422, 52062600) | 2 su 2 |
| LAV | VEP | 1 (51350695) | 0 su 1 |
| ABB | IST | 8 | 0 su 8 |

![La casella secondo stato e fase](img/guida-pef/casella-per-stato-e-fase.png)

*Quattro righe dell’archivio. **[A]***

- La referente crede che la stampa sia possibile solo sulle pratiche chiuse, senza una lavorazione attiva, e dice di non esserne certa (dichiarato **[O]**). Le due righe LAV con la casella e le otto ABB senza non la confermano.
- Lo **stato da solo non basta**: LAV ha la casella in due righe e non nella terza.
- Lettura nostra **[?]**: la casella compare quando la pratica ha **superato l’Istruttoria** (Proposta, Delibera, o approvata). Regge su 18 righe su 18, ma i video mostrano la casella anche su righe ABB di cui non conosciamo la fase **[V]**: se erano oltre l’Istruttoria la regola tiene, altrimenti no.
- Il simulatore oggi dà la casella alle righe APP e ABB: sbaglia le ABB in Istruttoria e le LAV in Proposta o Delibera ([8.1](#81-scarti-da-colmare-nel-simulatore-e-nel-grabber)).

### 3.4 Schede in alto e finestre

- Ogni pratica aperta ha la sua scheda **«PEF 2.0 - Pratica»**; **Elenco Pratiche** riporta alla lista.
- Dopo **Visualizza Pratica**, la scheda compare con l’occhio e mostra l’indicatore circolare mentre si carica. Il primo dettaglio visibile è **Verifica Preliminare → Elenco Soggetti** (08:29.900–08:31.300) **[V26]**.
- Nella pratica di riferimento aperta in lavorazione nel 2025 compare l’**ingranaggio**. Le aperture in visualizzazione del 2026 mostrano l’**occhio** **[A][O][V26]**. Il simulatore associa queste icone a **Avvia Lavorazione** e **Visualizza Pratica** **[E]**.

![Icona della scheda nei due modi](img/guida-pef/linguetta-modo.png)
- Aprire una pratica richiede circa 7 secondi nei video.
- Finestra **«pratica già in lavorazione»**: vista nei video, l’innesco reale non è noto **[?]**.
- Finestra **«Avvertenza»** alla chiusura: «Conferma» porta alla «Pagina logout PEF».

---

## 4. PEF 2.0, pagina per pagina

### 4.1 Cornice e testata

Ogni pagina di dettaglio ha la stessa cornice **[A]**:

- **menu orizzontale**: Cruscotto Pratiche, Dettaglio Pratica, Politiche Creditizie, Altre Funzionalità. Per le viste 4-9 si resta in Dettaglio Pratica;
- **riga di testata**: «Filiale: codice-nome - Istruttore: … Proponente: … Abi: … - **Tipo Pratica**: …». L’istruttore è una matricola o un nome; il proponente è un nome;
- **riquadro anagrafico**, con le etichette: NDG, denominazione, Natura Giuridica («PF PERSONA FISICA» oppure «CO COINTESTAZIONE FRA PERSONE FISICHE (PF)»), Gruppo, Banca leader, Classificazione, Segmento Comportamentale (un codice come FARES, FAIMP, FACOR, FARAC, FAMAR e la sua descrizione), Referente, Filiale, **Filiale relazione**, Cross Selling ABI;
- **Navigatore** a sinistra;
- area di lavoro larga 990 px, allineata a sinistra; sotto circa 1170 px compare lo scorrimento orizzontale.

Cosa cambia da pratica a pratica nel riquadro **[A]**: Segmento Comportamentale è valorizzato in 28 pratiche su 33; Natura Giuridica vale «CO COINTESTAZIONE» in 14; Cross Selling è «Non Disponibile» in 16. In poche pratiche compaiono **«Evidenze:»** con un’icona (vedi sotto), **«UNIPOL: Offerta commerciale…»** e **«Dest. nuova privacy»** con una data. Non sono campi, ma sono testo accanto a Filiale relazione, che lo è. Nessuna di queste differenze segue il tipo di pratica ([2.8](#28-cosa-cambia-nellinterfaccia-secondo-il-tipo)).

**L’icona di «Evidenze:».** Nella pratica 51185037 è un **cronometro giallo** **[O]**. Non è fra le 53 voci della legenda dell’elenco. Può essere una delle tre evidenze «(Mutui Casa Privati)» che il filtro elenca senza legenda, per analogia con gli orologi verde, giallo e rosa delle tre «(Small Business)» ([2.5](#25-evidenze)) **[?]**. La domanda alla referente è rimasta senza risposta: la schermata ricevuta mostra il tooltip di un’intestazione dell’elenco.

![Evidenze in testata](img/guida-pef/testata-evidenze-cronometro.png)

*Testata della pratica 51185037. **[O]***

![Tooltip dell’intestazione Assegnata](img/guida-pef/tooltip-intestazione-assegnata.png)

*La schermata ricevuta per questa domanda: nell’elenco, il tooltip «Assegnata a» sulla colonna Assegnata (pratica 51788077). **[O]***

La versione in testata è v1.0.1592 nella registrazione del 26/11/2026 e nelle schermate del 27/11/2026 **[V26][O]**.

### 4.2 Navigatore

I gruppi sono le fasi della pratica ([2.4](#24-fase)). Le voci disponibili dipendono dalla fase raggiunta e dalla modalità di consultazione. Spunte, pallino e matite indicano l’avanzamento della lavorazione bancaria. La tabella riporta i rami ricostruiti nel [Navigatore del simulatore](../bper-emulator/site/detail.js).

| Ramo | Voci che puoi incontrare | Quando serve al data entry |
|---|---|---|
| **Verifica Preliminare** | Elenco Soggetti, Recupero Segnalazioni | Apri **Elenco Soggetti** per la vista 4. |
| **Richiesta**, dove presente | Elenco Soggetti, Richiesta Cliente, Elenco Documenti, Stampe, Controlli di Fine Fase | Per leggere i soggetti verifica la testata e la presenza della tabella con NDG, denominazione e ruolo. |
| **Istruttoria** | Note alla Restituzione nelle pratiche restituite, Elenco Soggetti, Note Delibere Precedenti, Gestione Fidi e Garanzie, Analisi Soggetti, Situazione Banche, Controlli di Fine Fase, Iter e Chiusura | In **Gestione Fidi e Garanzie**, la scheda interna omonima dà accesso alle viste 5-8. La scheda interna **Note da Richiesta** apre la vista 9. Nella stessa barra puoi vedere **Note a Istruttoria** e **Dettaglio BPI**. |
| **Proposta**, **Parere**, **Delibera** | In Proposta compaiono Dati Riepilogo, Controlli di Fine Fase e Iter e Proposta. In Delibera compaiono Controlli di Fine Fase e Delibera Pratica. Per Parere manca un sottoalbero documentato. | La fase aiuta a orientarsi quando riapri una pratica avanzata. Per recuperare i campi torna al passo che contiene la rispettiva tabella. |
| **Funzioni** e **Collegamenti Rapidi** | Gestione Documentale, Stampe, eventuale Modulistica e collegamenti ad altre applicazioni | Se compare la checklist di Gestione Documentale, riapri **Istruttoria → Gestione Fidi e Garanzie → Note da Richiesta** per leggere la nota della vista 9. |

Il gruppo **Richiesta** aperto ha proprio le cinque voci della tabella, **[O]** (51185037, 52068422); sotto **Delibera** è scritto il nome di chi delibera **[O]** (51185037, 51350695). **Collegamenti Rapidi** elenca sedici voci: Schede WEB, Bilanci, Rating, Gruppi Aziendali, Acros WEB, Web for Control Sistem, Cerved New, PRB - Pricing Risk Based, CRM, Titoli - PI.CO., CLM, RDB Reportistica, Condizioni, Adeguata verifica, Visure ipocatastali, Tool Allineamento Tassonomico **[O]**.

![Navigatore con il gruppo Richiesta aperto](img/guida-pef/navigatore-richiesta.png)

*Pratica 51185037 (BMM), in visualizzazione: Richiesta aperto, «Note alla Restituzione» in Istruttoria, «BPI Mutui / Med. Creditizi» e «Evidenze:» in testata. **[O]***

In lavorazione il pulsante **Avvia Step Succ.** può portare da Soggetti a Fidi passando per **Note Delibere Precedenti**. In visualizzazione è disabilitato: si sceglie il passo nel Navigatore.

A 09:05, in visualizzazione, il gruppo **Istruttoria** viene aperto mentre resta visibile la pagina **Elenco Soggetti** di **Verifica Preliminare**. Dopo la selezione di **Gestione Fidi e Garanzie**, si apre la relativa area di lavoro e Verifica Preliminare risulta chiusa (09:10) **[V26]**.

### 4.3 Elenco Soggetti

Vista 4. La tabella ha due forme, secondo il gruppo del Navigatore da cui la apri **[A][V][R]**:

| Aperto da | Colonne |
|---|---|
| **Verifica Preliminare** (la vista 4 di riferimento) | NDG, Denominazione, Ruolo, Fase di recupero/Inserimento, Privacy, Titolare effettivo, Q.A.V., Azioni — **8** |
| **Istruttoria** | le stesse, con **CR Obbligatoria** e **CR Presente** dopo Titolare effettivo — **10** |

Con dieci colonne le prime tre, quelle dei campi, sono più strette e un nome lungo può andare a capo. CR Obbligatoria vale «SI»; CR Presente è un pallino. Si leggono NDG, denominazione e ruolo di ogni riga, nell’ordine a video.

In **Verifica Preliminare** il puntatore sulla denominazione apre un tooltip. Sul ruolo compaiono anche riquadri con l’elenco dei ruoli (08:43–08:52) **[V26]**. A 17:07.133 è visibile la variante a dieci colonne da **Istruttoria** nella scheda dedicata del browser **[V26]**.

![Elenco Soggetti da Verifica Preliminare](img/guida-pef/elenco-soggetti-richiesta.png)

*La forma a otto colonne, aperta da Verifica Preliminare: pratica 52068422. **[O]***

![Elenco Soggetti a dieci colonne](img/guida-pef/elenco-soggetti-dieci-colonne.png)

*La forma a dieci colonne, aperta da Istruttoria: pratica 52032077. In testata, sotto Gruppo, «UNIPOL: Offerta commerciale…». **[A]***

### 4.4 Gestione Fidi e Garanzie

Viste 5-8, sotto Istruttoria. Struttura identica in tutte le pratiche dell’archivio e in tutti i video **[A][V]**.

| Riquadro | Colonne |
|---|---|
| **FIDI** (proposti) | N° Fido, Rapporto, Descrizione, Scadenza, Importo(€), Tipo Op. |
| **Fidi in essere** | N° Fido, NDG, Rapporto, Descrizione, Scadenza, Importo(€) |
| **GARANZIE** (proposte) | N° Gar., Descrizione, Fido, NDG Denominazione, Imp. (€)/%, Tipo Op. |
| **Garanzie in essere** | N° Gar., Descrizione, Fido, NDG Denominazione, Imp. (€)/% |

Totali sotto le tabelle: Totale accordato in essere, Totale fidi sostituiti, Totale accordato proposto (di cui di altri NDG), Totale garanzie in essere, Totale garanzie estinte/liberate, Totale garanzie proposte.

Pulsanti: sotto i fidi **Aggiungi Fido**, seguito dal codice e dal nome di un prodotto, e la casella **Revisione dei Fidi a Revoca**; sotto le garanzie **Aggiungi Omnibus**. Compaiono solo nelle pratiche non Bstore ([2.8](#28-cosa-cambia-nellinterfaccia-secondo-il-tipo)): quando ci sono, la pagina è più lunga e le tabelle delle garanzie scendono. In visualizzazione «Aggiungi Fido» è un pulsante grigio senza nulla accanto, e in alto c’è un terzo pulsante, **Ripristina situazione in essere** **[O]**.

Sotto le garanzie la pagina prosegue con **Strategie Politiche Creditizie**, **Decalage** («Effettivo a -12 mesi», «Teorico a +12 mesi»), **Note alle Politiche Creditizie** e i pulsanti **Procedi** e **Avvia Step Succ.** **[O]**:

![Fondo della pagina Gestione Fidi e Garanzie](img/guida-pef/gestione-fidi-fondo-pagina.png)

*Il fondo della pagina, pratica 52068422. **[O]***

I sei campi vengono dalla **prima riga di FIDI**, anche quando c’è una seconda linea ([ADR 0028](adr/0028-tabelle-elenco-e-soggetti-lette-per-colonna.md)). I tooltip si aprono puntando la Descrizione ([2.7](#27-fidi-e-garanzie)). Schede interne della pagina: **Gestione Fidi e Garanzie**, **Note da Richiesta**, **Note a Istruttoria**, **Dettaglio BPI**.

### 4.5 Note da Richiesta

La vista 9 si trova nella scheda interna **Note da Richiesta**, nel riquadro **Nota della richiesta**. Puoi scorrere il testo per consultarlo. Per acquisirlo, espandi il riquadro e mostra insieme la testata della pratica, il titolo, l’autore, l’ultima riga e il bordo inferiore. L’agent legge un solo scatto alla volta e non ricompone una nota da più porzioni. Se necessario, allarga la finestra o regola lo zoom mantenendo leggibile il testo.

La registrazione mostra due righe visibili e scorrimento interno a 09:58.700. Un clic su **Nota della richiesta** espande il testo a 10:00.667. A 12:30 l’ispezione nel browser riporta `12px Arial, Helvetica, sans-serif` per il campo espanso **[V26]**. Il simulatore riproduce i due stati in modalità nativa. La finestra di cattura apre la nota già espansa **[E]**.

Nelle pratiche **Bstore** la nota inizia con un modello ricorrente **[A]**, con etichette come: Numero Finanziamento FICS, Codice immobile, Numero proposta DESK, Valore immobile presunto, IMPORTO RICHIESTO, IMPORTO INSERIMENTO PRE-VENDITA, IMPORTO PER PRIMA CASA. Nei video compare anche IMPORTO PER SECONDA CASA **[V]**. Sotto il modello c’è testo libero dell’operatore. Nelle pratiche **non Bstore** (BMS, BMM) il modello manca e la nota è tutta testo libero ([2.8](#28-cosa-cambia-nellinterfaccia-secondo-il-tipo)).

Sopra il testo, a destra, una riga porta nome e matricola di chi ha scritto la nota e la data **[O]**.

![Note da Richiesta](img/guida-pef/note-da-richiesta.png)

*Note da Richiesta, pratica 51350695 in visualizzazione; il testo è coperto. **[O]***

**Note a Istruttoria**, la scheda accanto. I due riquadri compaiono sia nella schermata della referente sia nella registrazione a 09:55 **[O][V26]**. La struttura della nota estesa è documentata dalla referente **[O]**:

1. riquadro **«Precedente nota all’Istruttoria»**, con tre aree: «Note al quadro fidi e garanzie», «Patrimonio Responsabile/Patrimonio Netto Tangibile Richiedente/i», «Patrimonio Responsabile/Patrimonio Netto Tangibile Garante/i». Nel caso visto sono vuote;
2. riquadro **«Nota all’istruttoria»**, con nome, matricola e data di chi l’ha scritta;
3. dentro, **«Note al quadro fidi e garanzie»**: un riquadro che scorre. Il testo **inizia con le stesse righe della Nota della richiesta**, poi una riga di trattini e una parte in più, «Note BPI Mutui:», con altre righe;
4. le due aree «Patrimonio Responsabile…», con un’icona di aiuto.

![Note a Istruttoria](img/guida-pef/note-a-istruttoria.png)

*Note a Istruttoria, stessa pratica; il testo è coperto. **[O]***

La referente dice che questa pagina **non si usa nella fase Checklist** (dichiarato **[O]**). Per il grabber è la pagina più facile da scambiare con la vista 9: stessa cornice, stesse schede, e un testo che comincia uguale. Si distingue dalla scheda attiva, in arancione, e dal titolo del riquadro: «Nota **della richiesta**» contro «Nota **all’istruttoria**» ([8.1](#81-scarti-da-colmare-nel-simulatore-e-nel-grabber)).

Da non confondere anche con la checklist di Gestione Documentale e con la scheda «Note» di **Q-Task** («Nota al deliberante»), che è un altro applicativo.

### 4.6 Altre pagine

Viste ma senza campi da estrarre.

| Pagina | Dove | Fonte | Emulatore |
|---|---|---|---|
| Recupero Segnalazioni | Verifica Preliminare | **[V]** | sì, valori inventati |
| Note Delibere Precedenti | Istruttoria | **[V]** | sì |
| Decalage, Note alle Politiche Creditizie | blocchi di pagina | **[V]** | sì, righe inventate |
| Gestione Documentale, con visualizzatore PDF | Funzioni | **[V]** | sì, documenti inventati |
| Analisi Soggetti, con la scheda «Privati» | Istruttoria | **[V]** 2025; esiste ancora (dichiarato **[O]**) | no ([5.3](#53-la-scheda-dentro-pef)) |
| Note a Istruttoria | scheda interna di Gestione Fidi e Garanzie | **[O]** | sì ([4.5](#45-note-da-richiesta)) |
| Dettaglio fido in modifica (Fido › Dettaglio Fido › Garanzie › Covenant, con «Nota al Fido») | lavorazione | **[V]**, solo PEF 2.0 da sola | no |
| Situazione Banche, Controlli di Fine Fase, Iter e Chiusura, Dati Riepilogo, Delibera Pratica | voci del Navigatore | nomi **[A][V]** | solo le voci |

---

## 5. Scheda Privati

Applicativo separato, una pagina lunga per cliente. **Non si apre da PEF**: dalla pagina principale dell’applicativo della banca, BSpace, si sceglie «Scheda Privati» in «Le mie procedure», al posto di «PEF 3.0 - Pratica Elettronica di Fido» **[O]** ([1.1](#11-gli-applicativi)).

**Chi la usa.** Secondo la referente la Scheda Privati, come la Scheda Immobili e l’emulatore AS-400, non è usata dagli operatori della **fase Checklist**, quella del nuovo strumento: serve nelle fasi successive, «Fidi» (delibera reddituale) e post delibera (documenti di stipula), e per questo «non rientra nell’analisi» (dichiarato **[O]**). Lo dice due volte; la seconda frase, presa alla lettera, dice che la Scheda «viene utilizzata» in fase Checklist: dal contesto manca un «non». 

**Decisione del 28/11/2026.** Si segue la referente: nella fase Checklist l’operatore **non apre la Scheda Privati**. I suoi 13 campi **restano fra i 45, facoltativi**: nelle pratiche della fase Checklist restano vuoti, e si compilano solo se la Scheda viene aperta per altri motivi. Vocabolario dei campi, colonne dell’Excel, modelli e simulatore non cambiano.

L’archivio ne ha una sola (pratica 52062600, ottobre 2026); i video ne mostrano una ventina, di luglio 2025. Dove i due periodi divergono vale l’archivio.

### 5.1 Sezioni e campi

| Sezione | Contenuto | Campi estratti |
|---|---|---|
| Testata | NDG (con zero iniziale), nome, «Ultima modifica», «Ultima validazione» | `ultima_validazione_scheda` |
| ENTRATE CONTINUATIVE › REDDITI DA LAVORO / PENSIONE | professione principale, Dal, numero mensilità, retribuzione annua netta, tipo contratto | 5 |
| › DATORE DI LAVORO | anagrafica, NDG del datore, dal/al, rating ufficiale, «CRIBIS CLASS - EX SCORE CGS» | 3 |
| › ALTRE ENTRATE CONTINUATIVE | mai vista con contenuto **[?]** | — |
| USCITE CONTINUATIVE | righe «USCITA CONTINUATIVA n»: Descrizione, Importo annuo, Scadenza, Debito residuo | nessuno |
| SITUAZIONE FAMILIARE | altri componenti del nucleo, di cui percepiscono reddito, importo totale annuo; abitazione | 3 |
| NOTE CONCLUSIVE | nota libera, in un riquadro che scorre | `note_scheda_privati` |

La pagina va letta in due tempi: la parte alta, poi il fondo dopo lo scorrimento. Le righe delle Uscite allungano la pagina e spingono in alto il riquadro del datore di lavoro.

### 5.2 Valori che cambiano con il cliente

| Caso | Cosa si vede | Fonte |
|---|---|---|
| **Ultima validazione** | data, ora e tempo trascorso: «(5 giorni fa)», «(una settimana fa)», «(2 settimane fa)», «(un mese fa)»; sotto il giorno anche le ore | **[A][V]** |
| **Dipendente** | tipo contratto (es. TEMPO INDETERMINATO), 12-14 mensilità, datore con nome | **[A][V]** |
| **Datore non cliente** | NDG 0, un nome e la scritta «NON CENSITO» | **[V]** |
| **Autonomo** | TIPO CONTRATTO «LAVORATORE AUTONOMO», 1 mensilità (12 per un socio d’impresa), riquadro del datore vuoto, senza «NON CENSITO» | **[V]** |
| **Pensionato** | mai visto; l’emulatore lo ricostruisce per analogia | **[?][E]** |
| **Uscite** | AFFITTO, MUTUO, PRESTITO AL CONSUMO, CESSIONE DEL QUINTO; fino a quattro righe; importi annui in migliaia | **[V]** |
| **Professioni** | catalogo ampio: operai e impiegati per settore, medici, militari, liberi professionisti, titolari, soci | **[A][V]** |
| **Professione secondaria** | riga in più con un altro «DAL», sotto il datore | **[V]**, un caso |
| **Finestra stretta** | fra 1200 e 1600 px le due colonne si stringono e le etichette vanno a capo | **[V]** |

L’emulatore copre dipendenti, autonomi, pensionati, le righe AFFITTO, PRESTITO AL CONSUMO e CESSIONE DEL QUINTO (al massimo due) e il tempo trascorso in giorni, settimane e mesi. Non copre MUTUO fra le uscite, la professione secondaria, l’impaginazione fluida e le professioni fuori dal suo catalogo ([README del simulatore](../bper-emulator/README.md)).

### 5.3 La Scheda dentro PEF

Nei video del 2025 la Scheda compare anche come **PDF dentro PEF**, in *Istruttoria → Analisi Soggetti → «Privati»* **[V]**, con i pannelli «Nota precedente al modulo scheda privati» e «Nota al modulo scheda privati». Lì i formati cambiano: «Ultima **Verifica**» con data ISO, «Dal» come `AAAA-MM`, etichette in minuscolo. A volte la Scheda mostrata è di un garante. La referente conferma che i dati della Scheda Privati confluiscono ancora in *Istruttoria → Analisi Soggetti → scheda «Privati»* (dichiarato **[O]**), e che anche questa pagina è fuori dalla fase Checklist; i formati di oggi non li abbiamo visti **[?]**. L’emulatore non la riproduce.

---

## 6. La stessa pratica in PEF 3.0 e in PEF 2.0

| Dato | In PEF 3.0 (Elenco Pratiche) | In PEF 2.0 (dettaglio) | Da dove lo prende l’estrazione |
|---|---|---|---|
| Numero pratica | colonna N° | testata | guida alla pratica, non è uno dei 45 campi |
| NDG | colonna NDG, fissa durante lo scorrimento | testata | entrambe; devono coincidere |
| Denominazione | colonna Denom., **tagliata** se lunga | testata, **per intero** | entrambe, vince il valore migliore |
| Tipo | **codice** (BMB, BMS, BMM) + tooltip | **Tipo Pratica per esteso** («BPI Mutui», «BPI Mutui / Med. Creditizi») | entrambe; il valore canonico è quello esteso |
| Stato | codice (LAV, ABB, APP…) | non mostrato | solo elenco |
| Fase | codice della riga, anche vuoto in APP | gruppo raggiunto nel Navigatore | solo elenco. Se la cella è vuota, lasciala vuota. |
| Creazione | colonna, dopo lo scorrimento | non mostrata | solo elenco |
| Evidenze | codici e icone, ultima colonna; un tooltip per ogni segno, il campo è quello di B | a volte l’etichetta «Evidenze:» in testata, con un’icona diversa | solo elenco |
| Filiale relazione | colonna Filiale | «Filiale relazione» in testata | entrambe |
| Importo | Importo € della riga | Importo(€) del primo fido | solo fidi |
| Soggetti, fidi, garanzie, note | non mostrati | le rispettive pagine | solo dettaglio |

L’**elenco** dà i codici e le date, il **dettaglio** dà i testi estesi e le tabelle. Per confrontare due letture della stessa pratica, verifica prima gli identificativi. Nella stessa sessione l’agent privilegia in generale la lettura valida più affidabile. I sei valori del fido e i relativi tooltip si possono completare tra letture solo se hanno in comune il numero del fido o il rapporto e nessuno dei due identificativi è in conflitto.

---

## 7. Uso con l’edge-agent

Si parte dalla riga della pratica in **Elenco Pratiche** e si termina confrontando i valori in **Dati estratti** con quelli a video. I numeri da 1 a 9 identificano le viste della pratica PEF di riferimento. Puoi entrare a metà percorso, tornare su una riga, saltare un tooltip assente e riprendere da un’altra scheda.

### 7.1 Dalla ricerca alle note

Nell’edge-agent apri **Cattura**. Per iniziare lascia **Nuova sessione** e premi **Avvia**. Per continuare una sessione salvata selezionala e premi **Riprendi**. Puoi poi scegliere **Riduci in tray** mentre lavori sul gestionale. In BSpace apri **PEF 3.0 - Pratica Elettronica di Fido** da «Le mie procedure». Nel gestionale entra in **Ricerca Pratica**, inserisci l’NDG richiedente o il numero pratica e scegli **Ricerca**. Nell’elenco verifica numero pratica, NDG e denominazione sulla *stessa riga*. Mantieni stabile ogni vista finché il testo è leggibile e la cattura viene accodata. Poi puoi cambiare pagina mentre l’estrazione prosegue.

| Vista | Cosa fare nel gestionale | Cosa leggere e come proseguire |
|---|---|---|
| **1 · Risultato ricerca** | Porta in vista le colonne identificative della riga. | NDG, denominazione, codice Tipo, Stato e Fase, se visibili. Se **Tipo** mostra **BMB**, soffermati sul codice per la descrizione estesa. È un gesto aggiuntivo in elenco, senza un numero di vista dedicato. Sposta il puntatore e scorri la tabella. |
| **2 · Colonne estese** | Scorri a destra con la barra **della tabella dei risultati in alto**. La coda BStore sottostante ha una barra propria. ABI, NDG e denominazione possono restare fissi mentre appaiono colonne come **Data Ass./Del.** e **Assegnata**. | Leggi Creazione e i codici Evidenze visibili sulla stessa riga. La data di assegnazione ha un altro significato. Puoi riportare la barra a sinistra in qualunque momento. |
| **3 · Tooltip Evidenze** | Se compare **B** in Evidenze, tieni il puntatore **sulla lettera B** finché vedi «Origination BSTORE». Ogni segno della cella ha il suo popup: su **V** compare «Prodotto Voucher», sulle icone il nome dell’icona. | Il campo è il testo di **B**: il popup di un altro segno non va letto al suo posto. **BM** e **BC** sono codici diversi da B, con un testo proprio. Mantieni distinti il codice della cella e la sua spiegazione. Esci dalla cella per richiudere. In assenza del codice o del popup, prosegui al dettaglio. |
| **4 · Elenco Soggetti** | Dal menu **⋮** della riga apri la pratica con **Avvia Lavorazione**: la pratica viene assegnata alla tua matricola. Se la voce non c’è, perché la pratica è in gestione alla banca o non è attiva, usa **Visualizza Pratica**: i campi sono gli stessi. Nel dettaglio individua **Elenco Soggetti**. | Controlla NDG e denominazione **di testata**, Tipo Pratica per esteso e Filiale relazione. Leggi NDG, denominazione e ruolo di ciascuna delle prime quattro righe, nell’ordine a video. Poi apri **Istruttoria → Gestione Fidi e Garanzie**. |
| **5 · Gestione Fidi e Garanzie** | Riporta in alto la tabella dei **fidi proposti**. Mostra le intestazioni e la prima riga senza fumetti. | Leggi dalla **stessa riga** n° Fido, Rapporto, Descrizione, Scadenza, Importo in euro e Tipo Op. Se il rapporto va a capo, includi entrambe le parti. Cerca poi lo stesso codice nella colonna **Fido** delle garanzie proposte. |
| **6 · Tooltip Fidi** | Sosta sulla Descrizione del primo fido. Nel riferimento è **M. CONSAP ≥ 80%**. | Leggi il testo esteso e verifica a quale descrizione appartiene. Esci dalla cella per ritrovare la vista 5. |
| **7 · Tooltip Garanzie, CONSAP** | Punta **CONSAP DR BIS** sulla riga collegata al fido della vista 5. Tieni visibili anche la descrizione breve e la colonna **Fido**. | Nel riferimento il testo contiene **DR SOSTEGNI BIS**. Nell’[esempio sintetico](manuale-utente.md#numero-illeggibile-o-garanzia-da-verificare) compare **457 - CONSAP DR BIS**. Se il collegamento al fido è dubbio, ripeti lo scatto. |
| **8 · Tooltip Garanzie, ipoteca** | Punta **IPOTECA I GR.** sulla riga collegata al medesimo fido. | Controlla che il testo indichi il primo grado. Se vedi più ipoteche, confronta il codice **Fido** di ciascuna. Prosegui con le note se la garanzia o il tooltip manca. |
| **9 · Note da Richiesta** | Seleziona **Note da Richiesta** e apri il riquadro **Nota della richiesta**. La scheda vicina **Note a Istruttoria** può iniziare con le stesse righe. | Controlla la scheda attiva in arancione e mostra tutta la nota in un solo scatto. Confronta il testo con PEF. Se la Coda segnala una differenza su cifre o segni, [riacquisisci la nota](manuale-utente.md#doppia-lettura-della-nota). |

Nella vista 4 del riferimento le tre righe portano i ruoli *Richiedente*, *Nuovo Garante/nuovo Datore Di Pegno* e *Cointestazione*. Altre pratiche possono presentare un solo soggetto, un garante istituzionale o una quarta riga. Mantieni per ogni riga i suoi tre valori e il ruolo come appare. L’NDG del Fondo di garanzia appartiene alla sua riga. L’identità da controllare prima di cambiare pratica resta quella della testata.

Prima di lasciare l’elenco, se hai aperto il tooltip **BMB**, verifica che la sua descrizione estesa sia arrivata nella riga della pratica. Quel tooltip richiede un controllo esplicito anche quando la guida indica che tutte le nove viste PEF disponibili sono state acquisite.

Per tornare a Soggetti riapri la voce omonima del Navigatore. Per tornare alla lista scegli la scheda **Elenco Pratiche** in alto.

### 7.2 Scheda Privati e verifica dei 45 campi

**Nella fase Checklist la Scheda Privati non si apre** (decisione del 28/11/2026, [capitolo 5](#5-scheda-privati)): il percorso finisce con le Note da Richiesta e i 13 campi della Scheda restano vuoti. Quello che segue vale solo quando la Scheda viene aperta comunque.

La Scheda Privati non si apre dalla PEF: si sceglie **Scheda Privati** in BSpace, «Le mie procedure» **[O]** ([capitolo 5](#5-scheda-privati)). Nel simulatore il pulsante **Apri Scheda Privati** è nella console.

Con la Scheda Privati aperta, confronta l’NDG della sua testata con il soggetto a cui appartiene. In una cointestazione può essere l’NDG del singolo titolare. Leggi prima la parte alta, poi scorri la **pagina** fino a Situazione familiare e alle Note conclusive. Se le note continuano, scorri anche **dentro il riquadro Note**. Verifica il testo completo nella riga finale. Le catture di parti successive di una nota possono produrre valori parziali.

| Sorgente del catalogo | Campi da controllare nell’output |
|---|---|
| **Risultato ricerca · 9** | NDG, denominazione, Tipo, Stato, Fase, Creazione, Evidenze, tooltip Evidenze B e Filiale relazione. La filiale di relazione si legge anche nella **testata del dettaglio**. |
| **Elenco Soggetti · 12** | Per ciascuna delle righe 1, 2, 3 e 4, **NDG, denominazione e ruolo**. Lascia vuote le terne per le righe assenti. |
| **Gestione Fidi e Garanzie · 10** | I sei campi del primo fido e i quattro tooltip di descrizione **BMB**, **M. CONSAP**, **CONSAP DR BIS**, **IPOTECA**. Il catalogo assegna BMB a questo gruppo, benché il testo si legga puntando il **Tipo nell’elenco**. Le colonne della tabella Garanzie servono a identificare la voce corretta. |
| **Note da Richiesta · 1** | Note della richiesta, dal riquadro omonimo della PEF. |
| **Scheda Privati · 13** | **Testata** — ultima validazione scheda. **Redditi da lavoro/pensione** — professione principale, Dal della professione, numero mensilità, retribuzione annua netta, tipo contratto. **Datore di lavoro** — anagrafica, rating ufficiale, Score CGS (CRIBIS Class). **Situazione familiare** — numero altri componenti del nucleo, di cui percepiscono reddito, importo totale annuo degli altri componenti. **Note conclusive** — Note Scheda Privati. |

Le nove viste PEF del riconoscitore coprono quattro pagine sorgenti. Scheda Privati è la quinta sorgente dei campi e rimane fuori da queste nove viste. In **Dati estratti** seleziona la pratica e usa **Vai al campo → Scheda Privati** per raggiungere uno dei 13 campi. In Excel questi campi restano nel gruppo **Note da Richiesta**. Sono facoltativi: nella fase Checklist restano vuoti, e una riga senza di loro è completa. Se li compili, controlla il titolare e riporta i valori leggibili nella riga corretta.

### 7.3 Quale pagina aprire adesso

**Se si apre per errore un altro fascicolo**, leggi il numero pratica nella guida. Puoi lavorare sul fascicolo appena riconosciuto oppure tornare alla finestra precedente. Mostra la testata dopo un cambio di VDI. Alla ripresa di un fascicolo già identificato ritrovi le sue viste acquisite, le esclusioni e il prossimo passo. Se la guida segnala un NDG in conflitto, confronta numero pratica e NDG sulla stessa testata prima di proseguire.

In **Cattura → Guida alla pratica** controlla l’NDG, il nome della vista e il suo stato. **Prossima vista** suggerisce un gesto a partire dalla posizione riconosciuta. Apri l’elenco delle viste per vedere insieme quelle **Da acquisire**, quelle da mostrare **Se presente**, quelle dichiarate **Non applicabile** e quelle già **Acquisite**. Controlla il numero pratica della testata prima di indicare che un tooltip manca.

| Situazione | Azione successiva |
|---|---|
| Sei entrato direttamente in **Note da Richiesta**. | Espandi la nota e acquisiscila per intero. Se mancano i dati finanziari, apri la scheda interna Fidi. Se manca Creazione, torna alla scheda in alto **Elenco Pratiche** e scorri la stessa riga. |
| L’agent ha segnato **Note** come acquisita mentre leggevi **Fidi**. | Verifica il numero pratica. Nella guida seleziona **Acquisita · Note da Richiesta** e premi **Da riacquisire**. La vista torna fra quelle mancanti della pratica. Apri **Note da Richiesta**, espandi la nota e ripeti lo scatto. Controlla le celle già compilate in **Dati estratti**. |
| Fidi risulta acquisita, ma manca il testo dell’ipoteca. | Torna a **Istruttoria → Gestione Fidi e Garanzie**. Nelle garanzie proposte cerca l’ipoteca di primo grado che indica lo stesso fido. Apri il suo tooltip e attendi lo scatto. Se il riferimento al fido è coperto, [ripeti la lettura](manuale-utente.md#numero-illeggibile-o-garanzia-da-verificare). |
| La pratica ha una sola garanzia. | Verifica il riferimento al fido. Se c’è soltanto l’ipoteca di primo grado collegata alla linea proposta, apri il suo popup anche se è **in prima riga**. Per la garanzia CONSAP assente puoi scegliere **Non applicabile** sotto **Se presente**. Usa **Ripristina** per rimetterla tra le viste da valutare per quella pratica. |
| La pagina è in caricamento o un altro programma copre PEF. | Riporta PEF in primo piano e attendi il caricamento completo. Se devi proseguire in un altro programma, ferma la cattura. Alla ripresa verifica il numero pratica. |
| La pagina PEF è visibile per intero ma la guida la identifica male. | Seleziona la vista corretta in **Cattura** e usa **Acquisisci ora**. Se l’agent è sul monitor da acquisire, si riduce a icona. Hai tre secondi per mostrare la pagina PEF o aprire il tooltip. Se usi un secondo monitor per l’agent, prepara la pagina prima di premere il pulsante. Controlla l’esito in **Coda**. |
| Torni alla ricerca e selezioni un altro risultato. | Scorri l’elenco, scegli la riga e apri il dettaglio PEF. Mostra la testata con il numero pratica. La guida avvia la checklist del fascicolo aperto. Se le Note sono già in coda e la testata è illeggibile, rendila nuovamente visibile prima di aprire un terzo risultato. Per verificare due righe con lo stesso NDG, confronta la colonna **Numero pratica**. |

All’avvio l’edge-agent chiede nome e cognome dell’operatore (finestra **EdgeAgent · Operatore**), e li chiede di nuovo a ogni avvio di cattura dopo il primo; **Cambia operatore** nell’intestazione li aggiorna. Il nome firma acquisizioni, correzioni, decisioni ed export; se manca, le pagine restano disattivate finché non viene indicato ([Operatore mancante](adr/0057-versioni-export-acquisizioni-operatore.md)). Per una pratica PEF il pulsante è **Esporta pratica N**: scrive una nuova versione solo quando la pratica è completa in tutte le sue sessioni. Una pratica incompleta non produce file, nemmeno parziale: resta in lavorazione e si riprende in seguito ([Nessun export parziale](adr/0058-nessun-export-parziale.md)). **Storico versioni** mostra versioni, acquisizioni, correzioni e decisioni. Se due sessioni hanno letto la pratica con NDG diversi, escludi quella errata indicando il motivo. [Versioni e operatore](adr/0057-versioni-export-acquisizioni-operatore.md)

Prima dell’export, verifica che le elaborazioni attese siano terminate. Una vista elaborata indica che l’edge-agent ha ricevuto un esito per quella lettura. Per stabilire che i valori sono corretti, confrontali con le celle, le righe e i tooltip del gestionale. In **Dati estratti** puoi correggere le celle di una pratica con NDG identificato e usare **Ripristina originale** dal menu della cella. L’NDG è protetto dalle modifiche. Le correzioni confermate si recuperano anche dopo la chiusura e confluiscono nell’Excel. Il testo di una cella ancora in modifica riappare come bozza. [Ripresa dopo un arresto](recupero-sessioni.md)

Per la distinzione fra pagina corrente, suggerimento, esito della lettura e pagine mancanti, consulta la [guida tecnica alla navigazione dell’edge-agent](navigazione-edge.md).

### 7.4 Visualizza Pratica o Avvia Lavorazione

Il menu **⋮** della riga apre la pratica in due modi. **Decisione del 28/11/2026, che sostituisce quella del 27/11: il data entry apre di base con «Avvia Lavorazione», come fa l’operatore; con «Visualizza Pratica» quando è l’unica voce possibile. Grabber e simulatore supportano entrambi i modi.**

Perché. La referente del data entry scrive che nella fase Checklist «si utilizza tipicamente **Avvia lavorazione**» (dichiarato **[O]**). Le sue schermate, e con loro l’archivio, sono in visualizzazione solo perché lavora in produzione e può aprire soltanto pratiche non attive, dove «Visualizza Pratica» è l’unica voce possibile: il «13 su 13» della tabella misura come è stato raccolto l’archivio, non l’abitudine dell’operatore. La decisione del 27/11/2026 si basava su quel conteggio.

| | Visualizza Pratica | Avvia Lavorazione (predefinito) |
|---|---|---|
| Quando si vede | 13 pratiche su 13 dell’archivio oltre la Verifica Preliminare **[A]** e tutte le schermate del 27/11/2026 **[O]**: pratiche non attive, aperte da chi non le lavora | la pratica di riferimento, in Verifica Preliminare **[A]**; i video del 2025 **[V]**; il modo tipico della fase Checklist (dichiarato **[O]**) |
| Effetto sulla pratica | nessuno | la pratica viene **assegnata alla matricola** di chi la apre (dichiarato **[O]**) |
| Icona della scheda in alto | occhio **[A][O]** | ingranaggio **[A]**, un solo caso ([3.4](#34-schede-in-alto-e-finestre)) **[?]** |
| Pulsanti delle pagine (Refresh, Procedi, Avvia Step Succ., Aggiungi Fido…) | grigi | attivi |
| Strumenti del Navigatore | grigi, tranne l’uscita | attivi |
| Navigatore | spunte sui passi già fatti; si ferma al passo raggiunto | i passi della lavorazione in corso |
| Testata | può nominare Istruttore e Proponente | come nel riferimento |
| Note da Richiesta | senza «Salva» | con «Salva» |
| Da Soggetti a Fidi | dal Navigatore: «Avvia Step Succ.» è grigio | anche con «Avvia Step Succ.» |
| **Campi estratti** | gli stessi | gli stessi |

I dati dei 45 campi non cambiano fra i due modi: cambiano i pulsanti e il contorno, cioè quello che il riconoscitore delle pagine vede attorno alle tabelle.

Come si sceglie il modo, oggi:

| Dove | Predefinito | Come avere l’altro |
|---|---|---|
| Test dal vivo (`live_test.py`, scenari in `live_scenarios/`) | **lavorazione**, dal 28/11/2026 | `{"key": "sim-006", "mode": "visualizzazione"}` nella lista `practices` |
| Simulatore aperto a mano, pratica inventata | lavorazione | aggiungere `?visualizzazione=1` all’indirizzo |
| Simulatore, pratica dell’archivio | visualizzazione oltre la Verifica Preliminare | `?visualizzazione=0` |
| Nove viste di cattura (`?capture=1`) | lavorazione, come la pratica di riferimento | non si cambia: è la taratura sulle schermate reali |

Nel simulatore la voce del menu decide il modo dal 28/11/2026; un `?visualizzazione=` nell’indirizzo lo forza ancora, e le prove dal vivo lo usano.

---

## 8. Varianti e casi particolari

Dall’audit del 26/11/2026 su archivio e video. «Effetto» dice cosa cambia per chi legge i campi.

| # | Variante | Dove | Fonte | Emulatore | Effetto |
|---|---|---|---|---|---|
| 1 | Colonne CR Obbligatoria e CR Presente | Elenco Soggetti aperto da Istruttoria | **[A][V][R]** | sì | colonne dei campi più strette e spostate |
| 2 | Etichetta «Evidenze:» con un cronometro giallo | testata PEF 2.0 | **[A][V][O]** | no | testo accanto a Filiale relazione |
| 3 | Riquadro anagrafico variabile | testata PEF 2.0 | **[A]** | valori fissi | testo di contorno |
| 4 | Navigatore di forme diverse (gruppo Richiesta, Note alla Restituzione, passi fino a Delibera) | PEF 2.0 | **[A]** | in parte | orientamento |
| 5 | Casella di selezione su alcune righe ([3.3](#33-elenco-pratiche)) | Elenco Pratiche | **[A][V][O]** | sì, sulle righe sbagliate | colonne spostate di 30 px |
| 6 | Dettaglio fido in modifica | PEF 2.0 da sola | **[V]** 2025 | no | stessi dati dei fidi in altra disposizione |
| 7 | Scheda Privati: uscite, autonomi, tempo trascorso | Scheda Privati | **[V]** | sì | vedi [5.2](#52-valori-che-cambiano-con-il-cliente) |
| 8 | Scheda Privati: PDF in Analisi Soggetti, finestra stretta, professione secondaria | Scheda Privati | **[V]** 2025 | no | formati e posizioni diversi |
| 9 | «SCORE CGS» al posto di «CRIBIS CLASS - EX SCORE CGS» | Scheda Privati | **[V]** 2025 | no, è la versione vecchia | nessuno oggi |
| 10 | Scala e zoom: 100%, 110%, 90%; finestre da circa 1160 a 1900 px | tutte | **[V]** | sì | il testo non si ingrandisce, cambia lo spazio |
| 11 | Scheda **Note a Istruttoria**, con lo stesso testo iniziale della nota della richiesta | PEF 2.0 | **[O]** | solo la linguetta | una lettura qui dà una `note_della_richiesta` plausibile e sbagliata |
| 12 | Fumetto dopo il codice ABB | Elenco Pratiche | **[A][O]** | no | un segno in più nella colonna Stato |
| 13 | Icona della scheda in alto: occhio o ingranaggio; che segua il modo di apertura è una lettura nostra **[?]** | PEF 3.0 | **[A][O]** | sempre ingranaggio | contorno della pagina |
| 14 | Finestre «Applicazione Filtro» e «Legenda Icone» sopra l’elenco | Elenco Pratiche | **[O]** | sì (dal 28/11/2026) | la riga resta visibile dietro, in grigio |

**Nessuna variante strutturale** è stata trovata in Gestione Fidi e Garanzie, nell’Elenco Pratiche e nel modello della nota.

### 8.1 Scarti da colmare nel simulatore e nel grabber

Ordinati per effetto sulla fedeltà. «Grabber» è l’edge-agent che riconosce le pagine e legge i campi.

| # | Scarto | Oggi | Da fare | Prova |
|---|---|---|---|---|
| 1 | **Richiesta, Modulistica, Aggiungi Fido, Aggiungi Omnibus** legati al canale | **corretto il 27/11/2026**: il simulatore li dà alle pratiche con codice BMS o BMM, inventate o dell’archivio, in lavorazione (pulsanti attivi) e in visualizzazione (grigi), e mai a BMB ([`pef-extra.js`](../bper-emulator/site/pef-extra.js), `viaRequest`). Nella finestra di cattura le garanzie scendono di 17 px e restano in vista anche con tre garanzie (misurato in Chrome) | eseguire `audit_truth.cjs` quando ci sarà Playwright | [2.8](#28-cosa-cambia-nellinterfaccia-secondo-il-tipo): 15 pratiche contro 19, archivio e video, senza eccezioni |
| 2 | Tipo **BMM** e Tipo Pratica **«BPI Mutui / Med. Creditizi»** | **corretto il 28/11/2026**: il database predefinito ha BMM con il tooltip «BPI Mutui Mediatori Creditizi» e BMB con l’evidenza BM, al posto dell’inventato BPS; una pratica per ogni tipologia osservata (`tip-01`…`tip-13`) | — | 3 pratiche e 1.653 fotogrammi video; 52067184 **[O]** |
| 3 | **Modello della nota** legato al canale | **corretto il 28/11/2026**: le pratiche Bstore (evidenza che inizia per B) aprono la nota con le dieci righe del modello, nell’ordine reale; BMS e BMM non ne hanno nessuna. Vale per il database predefinito e per i due insiemi di profili | — | 10/10 contro 0/5 |
| 4 | **Un tooltip per ogni segno** delle Evidenze | **corretto il 28/11/2026**: il puntatore su B, V, BM o BC mostra il testo del suo segno; solo quello di B è il campo `tooltip_evidenze_b` e la vista 3. Le prove dal vivo puntano la lettera B | — | 52126316, 52080736, 52130861 **[O]** |
| 5 | Tooltip del Tipo per **BMS** | il campo esiste solo per BMB | decidere se il campo vale per ogni codice | 52068422, 52135039 |
| 6 | Testata: «Evidenze:», «UNIPOL:», «Dest. nuova privacy», Segmento Comportamentale variabile | **corretto il 28/11/2026** per le pratiche inventate: Gruppo vuoto, «DEST. NUOVA PRIVACY 02/2024» o l’offerta UNIPOL; Cross Selling «N su 16» o «Non Disponibile»; a volte «Evidenze:» con il cronometro giallo. Le proporzioni sono quelle dell’archivio, la causa di ciascuna non è nota (scorciatoia commentata). Le pratiche reali tengono la testata di riferimento | — | [4.1](#41-cornice-e-testata) |
| 7 | Stato **ATT** nelle righe dell’elenco | **corretto il 28/11/2026**: la pratica tip-14 è In Attesa (Bstore, Istruttoria; la fase è un’ipotesi, scorciatoia commentata nel seed) | — | [2.3](#23-stato) |
| 8 | Riconoscimento delle pagine con i pulsanti in più | I pulsanti cambiano la disposizione della pagina. Manca una misura della testa di schermo separata per canale. | Provare il riconoscitore su Gestione Fidi di una pratica non Bstore, più lunga | 52068422, 51185037 |
| 9 | Scheda Privati: MUTUO fra le uscite, professione secondaria, finestra stretta, PDF in Analisi Soggetti | assenti | vedi [5.2](#52-valori-che-cambiano-con-il-cliente) e [5.3](#53-la-scheda-dentro-pef) | video 2025 |
| 10 | **Casella** di selezione | **corretto il 28/11/2026**: la casella è sulle righe APP e sulle LAV in Proposta o Delibera, non sulle ABB in Istruttoria; una riga spuntata rende pieno RICHIEDI STAMPE. La stessa regola è in [`list.js`](../bper-emulator/site/list.js), `bper_simulator_truth.py` e `list_font_metrics.json`. Resta un’ipotesi che torna sulle 18 righe (scorciatoia commentata) | — | 18 righe su 18 ([3.3](#33-elenco-pratiche)) |
| 11 | **Icone delle Evidenze** | **corrette il 28/11/2026**: per le pratiche inventate graffetta, fumetto, P e freccia seguono stato, fase e codici come nelle 18 righe di addestramento e controllo ([2.5](#25-evidenze)); il rombo e la freccia delle righe ABB restano estratti a sorte con le quote reali (4 su 18, 3 su 5), scorciatoia commentata | — | 18 righe **[A]** |
| 12 | **Legenda Icone** e **filtri** | **corretto il 28/11/2026**: «Legenda Icone» apre la finestra con le 53 voci; l’imbuto di Tipo, Stato, Fase ed Evidenze apre «Applicazione Filtro» con le voci reali (14, 6, 9, 56) e il filtro applicato nasconde le righe che non corrispondono. Gli imbuti di ABI, D.R., Area e Filiale restano inerti: non li abbiamo mai visti aperti | — | [2.5](#25-evidenze), [3.3](#33-elenco-pratiche) |
| 13 | Azioni nel menu ⋮ | Il menu a sei voci include Assegna fra Sospendi e Abbandona. Su ABB propone Visualizza Pratica e Monitoraggio Pratica. | — | [3.3](#33-elenco-pratiche) |
| 14 | **Icona della scheda** e fumetto delle righe ABB | «Avvia Lavorazione» apre con l’ingranaggio, «Visualizza Pratica» con l’occhio. Il fumetto delle righe ABB sintetiche mostra un motivo di esempio. | — | [3.4](#34-schede-in-alto-e-finestre), [2.3](#23-stato) |
| 15 | Scheda **Note a Istruttoria** | **corretto il 28/11/2026**: la scheda si apre con «Precedente nota all’Istruttoria» (tre aree vuote) e «Nota all’istruttoria», la cui nota comincia con quella della richiesta e prosegue con «Note BPI Mutui:»; nessun campo estratto, e lo stato di cattura resta l’ultima vista. Manca ancora la prova che il riconoscitore dell’edge-agent non la scambi per la vista 9 | — | [4.5](#45-note-da-richiesta) |
| 16 | Etichetta di **APP** | «Approvata», scelta come ipotesi | nessuna modifica: «Approvata» è fra i sei stati del filtro | [2.3](#23-stato) |
| 17 | Apertura della **Scheda Privati** | pulsante nella console | pagina BSpace «Le mie procedure» con le due voci. Bassa priorità: in fase Checklist la Scheda non si apre | [capitolo 5](#5-scheda-privati) |
| 18 | **Fidi e ruoli** delle pratiche inventate | **corretto il 28/11/2026**: primo fido «M.FOND.PRIVATI» (o l’inventato «M. IPOTECARIO» per i mutui su casa già posseduta), garanzia personale «FID LIM INATTO», garanti come «Nuovo Garante/nuovo Datore Di Pegno», cointestatari come ultima riga «Cointestazione» con il nome congiunto. Restano inventati i tooltip dei fidi diversi da M.CONSAP e la seconda linea «P. SPESE» | — | [2.6](#26-soggetti-e-ruoli), [2.7](#27-fidi-e-garanzie) |
| 19 | **Viste 7 e 8** nelle pratiche inventate | **corretto il 04/12/2026**: il simulatore dava le viste 7 e 8 alle prime due righe delle Garanzie. Ora segue il testo: 7 è il tooltip di CONSAP DR BIS, 8 quello di IPOTECA, in qualunque riga. Un tooltip che non riempie un campo, come FID LIM INATTO, non è una vista. Prima della correzione la vista 7 mostrava l’ipoteca in 57 pratiche inventate su 78 e la fideiussione in altre 12. | ricatturare i set del router e riaddestrarlo: le etichette 7 e 8 di `emulator-hd-v1` e dei set per forma di finestra vengono dalla regola vecchia | [2.7](#27-fidi-e-garanzie), `tests/browser/bper_pef_pages.cjs` |

Il carattere **Lato** dell’Elenco Pratiche è **corretto il 28/11/2026**: il simulatore lo include (licenza OFL) e lo disegna in due grandezze, come il vero elenco: intestazioni in grassetto da 12,4 px, valori da 11,5 px. Le due grandezze sono state adattate su Modal alle larghezze dei fotogrammi (colonne, nome intero e nome tagliato, bordi delle colonne d’identità), che ora tornano tutte. Lato vale per la tabella e il suo menu: conteggi, Legenda, pulsanti e titoli intorno restano in Segoe UI, perché in Lato scendono di 1 px rispetto alle schermate di riferimento 1-3. Il cambio è tenuto per le larghezze dei fotogrammi e perché su Modal e su Windows si disegnano gli stessi caratteri, non per la somiglianza dei pixel: sulle schermate 1-3 la differenza sfocata è 1,51 / 1,60 / 1,57 contro 1,47 / 1,48 / 1,45 del vecchio Segoe UI disegnato con Selawik. La Scheda Privati vera usa con ogni probabilità Lato, ma nel simulatore resta in Segoe UI: sostituirlo con Lato alla stessa grandezza peggiora il confronto con le cinque schermate di 52062600 (da 1,05-1,27 a 1,22-2,11), e una ritaratura elemento per elemento, come quella che è servita all’elenco, non è stata provata. Home e Ricerca usano Segoe UI nell’emulatore. Il confronto del 26/11/2026 documenta il loro layout. La misura del carattere in questa registrazione riguarda il campo di testo delle Note da Richiesta. [Riscontro](registrazione-pef-2026-11-26.md)

**Rischio di scheda sbagliata.** «Note a Istruttoria» sta accanto a «Note da Richiesta», ha la stessa cornice e una nota che comincia con le stesse righe e prosegue con altre («Note BPI Mutui:»). Se il grabber la prende per la vista 9, `note_della_richiesta` riceve un testo credibile e più lungo del vero: un errore che a colpo d’occhio non si vede. Oggi nessuna prova lo copre (scarto 15).

**Rischio di finestra sbagliata.** In alcuni video la Scheda Privati è affiancata a Q-Task, dove l’operatore ricopia nota, datore di lavoro e importi. L’agent ritaglia la finestra per titolo ([ADR 0001](adr/0001-normalizzazione-inquadratura-frame.md)): finché il ritaglio funziona Q-Task resta fuori.

---

## 9. Cosa non sappiamo

Domande da portare a un operatore o da verificare alla prossima registrazione.

| # | Domanda | Perché conta |
|---|---|---|
| 1 | Che codice a tre lettere hanno in elenco gli altri undici tipi di pratica? BMI esiste? | Conosciamo i 14 nomi e solo tre codici: BMB, BMS, BMM. |
| 2 | Quale dei due fumetti rosa della legenda è quello della cella Evidenze? | Le due voci della legenda hanno lo stesso disegno. |
| 3 | Che codice hanno lo stato Respinta e le fasi Preistruttoria, Valutazione, Completamento? | Mai visti in una riga. |
| 4 | Cosa indica il cronometro giallo accanto a «Evidenze:» in testata, e quando compare? | Chiesto il 27/11/2026: la schermata ricevuta mostra altro. |
| 5 | Cosa decide la casella di selezione delle righe? Vale «oltre l’Istruttoria»? | Sposta le colonne; la regola regge su 18 righe ma è una deduzione. |
| 6 | Com’è la Scheda di un pensionato? E «Altre entrate continuative» con contenuto? | Mai viste. Bassa priorità: i campi della Scheda sono facoltativi. |
| 7 | Com’è oggi la scheda «Privati» di Analisi Soggetti? | Sappiamo che esiste, non i suoi formati. |
| 8 | Varianti dei tooltip di fidi e garanzie (3 campi su 45) | Mai analizzate. |

I video del 2025 sono stati esaminati a un fotogramma al secondo. Gli stati più brevi possono mancare e le osservazioni valgono per le versioni registrate. Il [riscontro del 26/11/2026](registrazione-pef-2026-11-26.md) documenta la sessione più recente. Altre domande aperte sul software sono in [Domande aperte](08-open-questions.md).

---

## 10. Fonti e verifiche

| Cosa | Dove |
|---|---|
| Schermate reali, valori per campo, ruoli delle pratiche | [`data/README.md`](../data/README.md), [`schermate.csv`](../data/dataset/schermate.csv), [`valori.csv`](../data/dataset/valori.csv) |
| Le nove viste di riferimento (pratica 51350695) | [`fotogrammi.json`](../tools/reference/fotogrammi.json) |
| Le cinque viste della Scheda Privati | `scheda-privati-01…05` della pratica 52062600 |
| Conteggi dei campi e gruppi di esportazione | [`field_definitions.py`](../src/extraction/field_definitions.py) |
| Risposta della referente del 27/11/2026: testo e 31 schermate originali | [`data/fonti/2026-11-27-referente/`](../data/fonti/2026-11-27-referente/README.md), con l’indice di ogni immagine |
| Registrazione del 26/11/2026 **[V26]** e confronto con l’emulatore | [Riscontro con tempi e risultati](registrazione-pef-2026-11-26.md) |
| Immagini di questa guida | [`img/guida-pef/`](img/guida-pef/README.md): 31 ritagli oscurati, con la sorgente di ognuno |
| Ricostruzione delle pagine | [README del simulatore](../bper-emulator/README.md), [`site/`](../bper-emulator/site/) |
| Audit delle varianti (archivio e 42 video) e confronto per tipo | fuori dal repository, perché cita registrazioni reali: `D:\audit-varianti-pef\report\` (`RIEPILOGO.md`, `tipi-vs-ui.txt`), script in `tools\analyze_types*.py` |
| Decisioni | [ADR](adr/README.md) |

I fotogrammi dei video **[V]** non sono fra le immagini della guida: l’audit che li cita sta fuori dal repository, e qui non sono stati ripresi.

Le immagini reali attestano il contenuto delle viste. I gesti di ricerca, il menu di riga, gli scorrimenti, i ritorni e i cambi di scheda descritti qui sono quelli riprodotti dal [simulatore](../bper-emulator/site/app.js). Le immagini di passaggio verso Scheda Immobile, Gestione GEP o FICS documentano altro lavoro dell’operatore e restano fuori dai nove stati PEF.

**Come aggiornare questa guida.** Una riga nuova porta sempre la sua sigla di fonte. Un dato che passa da ipotesi a osservato cambia sigla ed esce dal [capitolo 9](#9-cosa-non-sappiamo). Nessun dato di clienti reali, nemmeno nelle immagini: un ritaglio nuovo si controlla a vista prima di aggiungerlo.
