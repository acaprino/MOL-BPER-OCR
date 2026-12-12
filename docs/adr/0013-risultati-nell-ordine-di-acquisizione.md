# 0013 — Pubblicare un prefisso contiguo per sessione

- **Stato:** Accettato
- **Data della decisione:** 2026-09-11

## Decisione

Due letture dello stesso job possono terminare in ordine inverso. All'accettazione il client assegna a ogni cattura un progressivo e conserva pagina e contesto. Se i risultati 0 e 2 sono pronti, pubblica 0. Quando arriva 1, pubblica anche 1 e 2. Un errore di estrazione occupa il suo posto. Ogni sessione avanza indipendentemente.

Il segnale di completamento permette al worker di confermare la visita. Per tabella ed Excel il client pubblica invece le righe consolidate da `PracticeEngine` nell'ordine degli scatti. Due valori a pari confidenza conservano così lo stesso vincitore anche dopo un riavvio. Il recupero conserva i progressivi ([0039](0039-recupero-sessioni.md)), il contesto identifica la pratica ([0043](0043-stato-pratica-e-blocco-cattura.md)).

## Verifica

[I test del client](../../tests/test_local_extraction_client.py) coprono completamenti fuori ordine, errori, job distinti e rifiuto di un invio dopo la chiusura.
