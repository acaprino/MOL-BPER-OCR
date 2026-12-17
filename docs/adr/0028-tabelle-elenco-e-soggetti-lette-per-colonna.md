# 0028 — OCR, allineamento LiLT e tabelle di Elenco, Soggetti e Fidi

**Stato** · Accettata  
**Origine** · 07/11/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0022, 0026

## Motivazione e scelta

La geometria delle intestazioni vincola righe e colonne. Addestrare LiLT allineando i valori attesi alle parole realmente lette. Gli errori imputabili al testo OCR e quelli di associazione richiedono verifiche distinte.

## Conseguenze e limiti

Conservare l’abbinamento fra lettore, vocabolario e checkpoint. Verificare separatamente righe troncate, intestazioni mancanti e tabelle con più fidi. Le misure sono nella [guida OCR](../ocr-lilt.md).

<a id="adr-0028"></a>

## Tabelle Elenco e Soggetti lette per colonna

**Soggetti.** `_subject_cells()` legge per colonna: il modello dice che la pagina ha i soggetti,
la testata della tabella dice cosa è ogni parola. Le righe sono i numeri sotto `NDG`, allineati a
destra. Denominazione e Ruolo sono allineati a sinistra: una colonna parte dal bordo sinistro
della sua testata e finisce a quello della successiva. Se la testata non si legge intera, restano
i ruoli del modello.

**Elenco.** `_list_columns()` si applica alla tabella con `ABI` e `Denom.` in testata, ed è un
filtro: qui una cella può contenere icone che l'OCR legge come parole, quindi le parole restano
quelle scelte dal modello. Una parola con il ruolo Tipo, Stato, Fase, Creazione o Evidenze deve
stare entro un'altezza di parola dalla sua testata (le celle revisionate stanno entro 0,6). Senza
la testata del ruolo non si può distinguere una colonna fatta scorrere via da una testata letta
male: il ruolo perde solo le parole entro due altezze da un'altra testata nota. La colonna
Evidenze resta sempre a destra, quindi senza la sua testata conserva le sue parole.

La somiglianza per riconoscere una testata sale da 0,75 a 0,8: a 0,75 `Importo` valeva `Tipo`.

La metrica passa a `strict-v6-table-columns`: le stesse predizioni danno valori diversi, quindi i
rapporti precedenti non si confrontano con i nuovi senza ricalcolo.

### Conseguenze e verifica

Dalle etichette revisionate nessun campo supervisionato si perde: 0 su 638 in addestramento, 0 su 126 in
controllo, 0 su 287 in altre pratiche revisionate. Letti soltanto per colonna, senza i ruoli del
modello, i Soggetti sbagliano solo dove sbaglia l'OCR: `KOLAALTIN`, `LA MORGIAANDREA`, `Coinstine`,
`LANDOGNAANTONINO`; nelle altre pratiche revisionate nessun errore.

Con le stesse predizioni, sulle 9 pratiche misurate da modelli che non le hanno viste si passa da 342 a 348 campi esatti
su 360, con Soggetti 51/51: tutti i 12 errori rimasti sono letture dell'OCR. In controllo
resta 139/146.

Le regole vengono dagli errori di quelle pratiche, quindi lì la stima è ottimistica: il test
non è stato usato per ricavarle e la prova cieca resta il test sigillato. Se
l'applicazione cambiasse le testate, i Soggetti tornerebbero ai ruoli del modello e il filtro
dell'Elenco smetterebbe di togliere parole, invece di sbagliare colonna.

`test_training_evaluation.py` copre cella letta sotto la testata, parola nella colonna sbagliata,
parola fuori tabella, cella su due righe, NDG non predetto, pulsante sotto la tabella, pagina senza
soggetti e testata incompleta; per l'Elenco la colonna sbagliata, la colonna fatta scorrere via, la
testata letta male, `Importo` non preso per `Tipo`, la colonna Evidenze e le pagine senza quella
tabella.

### Confini di riga e identità di testata

Una denominazione a capo può iniziare sopra il centro verticale del suo NDG. La tolleranza di 0,75 altezze di parola comprende lo scarto massimo osservato di 0,56 e mantiene separate le righe. Quando sulla stessa riga sono leggibili l’etichetta `NDG:` e il trattino, il testo intermedio identifica il cliente e quello successivo dà la denominazione. In assenza dei delimitatori si usano i ruoli del modello. Queste regole impediscono di attribuire al cliente le parole del proponente o del garante. [Decodifica e casi di regressione](../../tests/test_training_evaluation.py)

<a id="adr-0022"></a>

## Allineare i valori attesi alle parole OCR per addestrare LiLT

Nella costruzione storica dei bundle da revisione, il pacchetto offline `training/` legge valori e stati approvati nella revisione completata. Per i dataset correnti la verità proviene dal DOM dell'emulatore (ADR 0044). Il costruttore conserva testo OCR e valori attesi separatamente. Supervisiona
parole individuate con testo esatto e geometria verificata (ordinando le celle
multi-riga secondo le righe visive della cella); maschera conflitti e osservazioni
incerte circoscrivendo il riquadro di incertezza alla regione del campo. Nelle note,
nella data di validazione, nella scadenza e nel tipo operazione può utilizzare le
parole esatte in ordine, mascherando quelle lette male. Le assenze non ricevono un
riquadro sintetico. Il valore letterale `N/D` non diventa un'assenza.

Gli insiemi vengono separati per pratica prima dell'addestramento. Il controllo
rifiuta anche NDG di soggetti o immagini identiche che attraversano il confine.
Il manifest lega il corpus e l'ordine delle classi a un'impronta del contenuto.

Il modello parte dal LiLT pubblico preaddestrato, con una nuova testa per i ruoli
BPER. Ogni parola mantiene i propri sottotoken; nessuna parola viene troncata dal
limite della sequenza e il blocco tabella `FIDI` non viene spezzato dalla sua
intestazione tra finestre diverse. Varianti numeriche (che preservano gli zeri
delle migliaia) e geometriche contenute riguardano solo copie di addestramento.
La validazione sceglie l'epoca in base all'accuratezza sui campi completi (con
spareggio su F1 delle parole non-nota e F1 complessiva); il test viene misurato
dopo la scelta.

Un'esecuzione GPU esplicitamente avviata è limitata e produce una nuova versione;
il modello scaricato è caricabile su CPU. I pesi distribuiti e il loro impiego nel desktop sono descritti nell’ADR 0041.
Le metriche dei campi includono tutti i valori revisionati della popolazione
valutata, anche quelli esclusi dalla perdita per errori OCR. Disponibilità OCR,
F1 delle parole e accuratezza dei campi rimangono misure distinte.

### Conseguenze e verifica

I valori corretti possono alimentare l'addestramento senza trasformare errori OCR
in risposte corrette fittizie. Non si dichiara validato un campo senza esempi nelle
pratiche di prova. Servono ulteriori pratiche per misurare i campi presenti in una
sola pratica e ulteriori miglioramenti dell'OCR per recuperare cifre lette male.

`test_training_dataset.py` copre archivio, assenze, supervisione e separazione;
`test_training_alignment.py` copre geometria e parole verificate;
`test_training_model.py` copre sottotoken, split e ciclo reale di salvataggio e
ricaricamento; `test_training_evaluation.py` copre ricostruzione e confronto rigoroso.

<a id="adr-0026"></a>

## Celle Fidi lette per colonna sotto la testata della tabella

Il modello trova la riga, la testata dice cosa è ogni parola. `_fidi_cells()` parte dal numero
di fido predetto più in alto nella prima riga visibile di FIDI, anche quando lo scorrimento la porta a F2
e legge i cinque campi per colonna, anche le parole che il modello ha dato ad altri ruoli o allo
sfondo:

- una colonna finisce a metà strada verso la testata successiva, perché le celle sono centrate;
- la prima parte dal numero di fido, perché un rapporto su una riga è più largo della sua testata;
- l'ultima finisce prima della colonna numero della tabella di destra, che ne resta fuori;
- una parola appartiene alla cella se il suo centro sta nella colonna, entro 0,9 altezze dal
  numero (`FIDI_CELL_REACH`) e prima della riga successiva. Le parole delle celle stanno entro
  0,61 altezze, tooltip e riga successiva iniziano da 1,18.

Una cella senza parole resta vuota. La testata tollera le letture sbagliate dell'OCR
(`Deacrizione`, `Típo`, `Tip`). Se non si legge intera, o se il numero non sta a sinistra di
Rapporto (un numero della tabella Garanzie), restano i ruoli del modello: oggi succede su 2
schermate, `51788077__GestioneFidi` e `51788077__GestioneFidi_Tooltip2`.

La metrica passa a `strict-v5-fidi-columns`: le stesse predizioni danno valori diversi, quindi i
rapporti precedenti non si confrontano con i nuovi senza ricalcolo.

### Conseguenze e verifica

Dalle etichette revisionate nessun campo si perde: 0 su 574 in addestramento, 0 su 126 in controllo,
0 su 287 in altre pratiche revisionate, e nessuna parola etichettata cade fuori dalla sua colonna.

Su 9 pratiche revisionate, misurate da modelli che non le hanno viste, con le regole di questo ADR e
delle regole per i soggetti, oggi nell'ADR [0028](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) due modelli passano da
275/360 a 312/360 e da 307/360 a 340/360 campi esatti, con Fidi non vuoti 88/106 e 104/106.

In validazione entrambi restano a 139/146: i 7 errori sono tutti letture dell'OCR, e G5 Fidi resta
a 22/25 contro le 23/25 richieste.

La regola è ricavata dagli errori di quelle pratiche, quindi lì non è più una stima
indipendente: al momento della misura del 7 novembre il candidato non era ancora stato valutato sul test finale. Se l'applicazione cambiasse la testata della tabella, la lettura tornerebbe ai ruoli
del modello invece di sbagliare colonna.

`test_training_evaluation.py` copre la parola nella colonna giusta, la cella a capo, la tabella di
destra, la cella vuota, tooltip e riga successiva, il rapporto largo, la testata letta male o
incompleta e il numero della tabella Garanzie.

#### Perché la prima riga visibile

I sei campi sono scalari. Unire F1, F2 e numeri della tabella Garanzie produce valori come `F1 F2 F1 F2`. La regola iniziale limitava le parole alla prima riga, anche quando il numero della successiva era visibile solo nell'OCR. Il difetto emerse sulla pratica di test 51531667: quella pratica ha guidato la scelta. Le metriche v3 e v5 documentano passaggi storici. Il decodificatore condiviso usa oggi `strict-v6-table-columns` (ADR 0028).
