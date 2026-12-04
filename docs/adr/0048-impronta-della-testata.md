# 0048 — Confrontare la testata della pratica con un’impronta senza OCR

- **Stato:** Accettato
- **Documentato il:** 2026-12-04

Le viste di dettaglio di una pratica mostrano la stessa striscia sotto il menu: Abi, Tipo Pratica, N° Pratica e la barra dell’NDG. Il desktop ne calcola un’impronta sul frame grezzo normalizzato, prima del preprocess OCR, e la usa per due casi in cui il numero pratica letto dall’OCR manca. [Impronta della testata](../../src/edge-agent/header_signature.py)

## Che cosa risolve

| Caso | Prima | Ora |
|---|---|---|
| Una vista di un’altra pratica, senza numero letto, compare fra due letture della pratica A nello stesso contesto | Il frame anonimo veniva unito ad A e poteva vincere la fusione dei campi | Il frame con testata diversa da quelle di A resta non assegnato |
| Un frame non riconosciuto, per esempio una pagina in caricamento, compare fra due dettagli della stessa pratica | Il dettaglio successivo apriva un nuovo contesto e i frame anonimi del precedente restavano senza numero | Se ogni acquisizione del contesto ha mostrato la stessa testata e il dettaglio successivo la mostra ancora, il contesto prosegue |

## Uso asimmetrico dell’esito

Il confronto risponde «stessa», «diversa» o «non confrontabile».

- **«Stessa» unisce.** Il worker mantiene il contesto solo quando l’unico motivo della nuova selezione sono frame non riconosciuti e la testata coincide con quella dell’acquisizione precedente. Serve inoltre che ogni acquisizione del contesto abbia mostrato una testata uguale alla precedente. Un’acquisizione senza testata, come una vista scorsa o un tooltip, oppure non confermata, interrompe questa catena: potrebbe venire dalla scheda di un’altra pratica. Elenco, vista sconosciuta, cambio di finestra, pausa, blocco e scatto dopo un blocco richiedono la selezione come prima.
- **«Diversa» rifiuta soltanto un’unione.** Il consolidamento non unisce alla pratica N un frame in attesa la cui testata è diversa da quelle dei frame numerati di N nel contesto. In quel caso del segmento in attesa si uniscono solo i frame confermati come «stessa». Gli altri restano non assegnati, con o senza testata, perché un frame confermato prova soltanto sé stesso. Se due frame numerati della stessa pratica nel contesto risultano «diversa», la cattura non è stabile al pixel: per quella pratica «diversa» non rifiuta più nulla e i frame in attesa si uniscono come prima.
- **«Diversa» non blocca la cattura, non forza una selezione e non avvisa l’operatore.** «Non confrontabile» e impronta assente lasciano il comportamento precedente.

L’impronta viaggia con il frame: il worker la passa a `ingest_frame()`, l’archivio di recupero la salva come settimo elemento dell’intestazione `P1` e il risultato pubblicato la riporta in `_header_signature`. Le intestazioni precedenti, a tre, quattro e sei elementi, si leggono senza impronta. Il contrario non vale: una versione precedente non legge le catture in attesa a sette elementi, quindi tornare indietro di versione con catture in sospeso ne impedisce il recupero. L’esito e le distanze di ogni frame rifiutato vanno in `edge-agent.log`, una volta sola, mai nell’interfaccia. [Consolidamento](../../src/edge-agent/practice_consolidation.py) · [Worker](../../src/edge-agent/workers/capture/bper_capture_worker.py) · [Frame in attesa](../../src/edge-agent/session_frames.py)

## Misure

Sui 240 screenshot dell’archivio:

| Misura | Risultato |
|---|---|
| «Stessa» fra due pratiche diverse | 0 su 9.149 coppie, comprese coppie sintetiche dello stesso cliente con una sola cifra diversa |
| «Diversa» fra pagine della stessa pratica, catture stabili al pixel | 0 |
| «Diversa» fra pagine della stessa pratica, 9 pratiche ricampionate a ogni screenshot | 96 su 103 coppie |
| Tempo di calcolo per frame | circa 6 ms |

«Stessa» è quindi affidabile. «Diversa» è affidabile solo su catture stabili al pixel. Il preprocess OCR ingrandisce, affila e stira il contrasto: sull’immagine preprocessata le soglie misurate non valgono, per questo l’impronta si calcola sul frame grezzo.

## Questione aperta

I frame della VDI dal vivo potrebbero non essere stabili al pixel. In quel caso «diversa» comparirebbe anche fra pagine della stessa pratica. L’effetto sarebbe un numero minore di unioni: frame anonimi non assegnati e contesti non prolungati. Dati di una pratica non finirebbero in un’altra. Le righe di log permettono di misurare la stabilità sul campo.

## Verifica

I test usano due pratiche dell’archivio stabili al pixel e alla stessa scala. [Impronta](../../tests/test_header_signature.py) · [Consolidamento](../../tests/test_selected_practice_flow.py) · [Ciclo di cattura](../../tests/test_bper_capture_lifecycle.py) · [Frame in attesa](../../tests/test_session_frames.py)
