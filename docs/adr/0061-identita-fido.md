# 0061 — Conservare insieme i dati dello stesso fido

**13 dicembre 2026** · Integrazione della [0056](0056-export-per-pratica-tra-sessioni.md) per le pratiche con numero PEF.

## Problema

Quando si scorre la tabella FIDI, la prima riga visibile può cambiare. Scegliendo ogni cella in base alla sola confidenza, una lettura di F1 da 100 euro e una di F2 da 900 euro potevano produrre una riga F1 da 900 euro. Il problema si presentava anche alla riapertura di una pratica, se la nuova sessione leggeva un fido diverso con una colonna mancante.

## Decisione

Numero fido, rapporto, descrizione, scadenza, importo e tipo operazione appartengono alla stessa riga. Due letture si completano a vicenda solo quando hanno almeno un identificativo in comune tra numero fido e rapporto e concordano su tutti gli identificativi confrontabili. Gli zeri iniziali sono significativi.

- Nella stessa sessione si conserva il primo fido completo. La vista 5 richiede numero fido, descrizione e importo. Fra righe parziali si privilegia quella con numero fido, poi quella con rapporto, poi la più completa. A parità prevale la prima. Per lo stesso fido resta la scelta per confidenza.
- Tra sessioni si parte dal fido identificato letto più di recente. I dati delle letture compatibili seguono la precedenza temporale della 0056. Una riga priva di identificativi può essere conservata da sola.
- Le correzioni confermate dall’operatore restano prioritarie. Il raggruppamento storico basato sul solo NDG rimane invariato.

Il controllo separa letture diverse. Un errore già presente dentro un singolo scatto richiede ancora il confronto della prima riga con il gestionale.

Il client verifica inoltre il formato del numero pratica prima di pubblicare il risultato, con la stessa regola dello storico. Valori strutturati al posto di una cella o confidenze non valide producono un errore della lettura. Il progressivo resta disponibile per il recupero e le letture successive possono proseguire.

## Verifica

[Consolidamento per pratica e fra sessioni](../../tests/test_practice_across_sessions.py) · [Rilettura del file Excel dopo il recupero](../../tests/test_practice_export.py) · [Letture non valide e continuità della coda](../../tests/test_local_extraction_client.py).
