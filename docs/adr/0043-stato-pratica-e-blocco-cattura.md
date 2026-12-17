# 0043 — Identità PEF, copertura e blocco al cambio di pratica

**Accettata il 2026-12-03 · Aggiornata il 2026-12-17**  
Integra 0048 e la verifica 0051 (senza stato formale). Implementata in `screen_workflow.py`, `capture_navigation.py`, worker, client e consolidamento.

## Contesto e decisione

Un cliente può avere più fascicoli. Due schede possono restare aperte, una lettura può terminare dopo il cambio di finestra. Per le sessioni PEF il numero della pratica distingue riga, checklist e verità del replay. Il raggruppamento storico per NDG resta per i dati precedenti.

1. Ricerca e scorrimento elenco non aprono la pratica. Senza riga identificata l’elenco è consultazione. Stato e fase dell’elenco verificato seguono l’ordine degli scatti. Solo la testata attiva del dettaglio può verificare il numero. Una scheda inattiva leggibile o i dati anagrafici non confermano il fascicolo o la tabella Soggetti.
2. Una sessione appartiene a un processo. Ogni acquisizione fissa progressivo, contesto, pratica conosciuta, impronta, processo, revisione e requisiti per vista prima dell’inferenza. Uno stesso contesto non può accorpare numeri incompatibili. Risposte tardive e recupero seguono la fotografia dello scatto. Il replay associa la verità per numero al momento della cattura. Senza numero resta possibile misurare il riconoscimento delle viste.
3. Il [catalogo](../../src/edge-agent/assets/workflow.json) collega le nove viste a pagina, selezione, Navigatore e campi. Per la copertura servono 1, 2, 4, 5 e 9. I tooltip 3, 6, 7 e 8 sono facoltativi. Mappa conserva visite e ritorni, la guida suggerisce il passo utile e consente di ripristinare un tooltip escluso per quel fascicolo. Vedere una pagina non garantisce di averne acquisito i campi.
4. Cambi incompatibili, salti con viste mancanti e uscita dal flusso durante una pratica possono bloccare le nuove acquisizioni. Alla ripresa serve un dettaglio valido per verificare l’identità. Un numero incompatibile chiude il contesto. Un’incertezza di attribuzione resta da verificare. La coda già accettata conserva il proprio contesto.

## Impronta ausiliaria e limiti

`header_signature.py` confronta la striscia ABI, tipo, numero e barra NDG sul ritaglio grezzo. Ingrandimento e contrasto alterano le distanze. La firma non inventa un numero.

- **Stessa.** Permette di attraversare un intervallo di soli frame non riconosciuti se ogni acquisizione ha una firma concorde e la successiva la conferma. Una firma mancante interrompe la catena. Elenco, cambio finestra, pausa o blocco richiedono comunque la selezione.
- **Diversa.** Può impedire di unire frame anonimi alla pratica verificata senza bloccare il worker. In un segmento discordante si recuperano solo quelli confermati individualmente. Se anche due letture numerate della stessa pratica divergono, il veto per quella pratica non è affidabile e si disattiva.
- **Non confrontabile.** Restano i vincoli di contesto e NDG. In VDI il ricampionamento può ridurre le associazioni. Le distanze dei rifiuti servono alla diagnosi nel log.

[Guida e riscontri](../navigazione-edge.md) · [Impronta](../../tests/test_header_signature.py) · [Selezione](../../tests/test_selected_practice_flow.py) · [Stati](../../tests/test_workflow_state_machine.py) · [Replay](../../tests/test_bper_live_harness.py)
