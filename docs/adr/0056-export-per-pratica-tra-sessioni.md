# 0056 — Una riga per pratica fra sessioni, con correzioni e identità delle righe

**Accettata il 2026-12-11 · Aggiornata il 2026-12-17**  
Assorbe 0033, 0053 e l’integrazione 0061 del 13 dicembre, priva di stato esplicito. L’ammissibilità del file dipende da [0058](0058-nessun-export-parziale.md).

## Problema e criterio

L’operatore può riprendere la stessa pratica il giorno dopo. Una tabella scorsa cambia la prima riga visibile. Scegliere per posizione e confidenza globale può associare l’importo di un fido a un altro o far prevalere un dato vecchio.

`practice_consolidation.py` ricostruisce per [numero PEF](0043-stato-pratica-e-blocco-cattura.md) la riga delle sessioni ammesse. Nella stessa sessione `pick_best` preferisce il valore presente, poi la confidenza maggiore, conservando il precedente a parità. Tra sessioni prevale l’ultima lettura utile per campo. Un’assenza non cancella il valore precedente. Stato e fase dell’elenco verificato seguono il tempo di acquisizione.

## Identità prima del confronto

| Unità | Vincolo di fusione |
|---|---|
| Soggetto | Associare NDG normalizzato, denominazione e ruolo alla stessa persona. Un NDG nuovo con nome uguale ignorando maiuscole e spazi può correggere quello letto male solo se il soggetto non è già assegnato nello scatto. Due righe dello stesso scatto restano distinte. Scegliere le celle entro il soggetto e tenere fino a quattro posizioni in ordine di prima comparsa. |
| Soggetto senza NDG | Omettere se esistono soggetti identificati. Altrimenti per posizione conservare la tupla intera con più celle e poi la migliore confidenza minima. Mescolare frammenti anonimi creerebbe persone inesistenti. |
| Fido | Numero, rapporto, descrizione, scadenza, importo e tipo operazione viaggiano insieme. Occorre almeno un identificativo comune fra numero e rapporto e accordo su tutti quelli confrontabili, zeri iniziali inclusi. Una riga anonima può solo restare autonoma. |
| Descrizioni estese | I testi del fido, di CONSAP DR BIS e dell’ipoteca seguono la stessa identità di linea anche in un export storico per NDG. La loro presenza lascia invariato il punteggio di completezza. Se l’OCR legge più riferimenti F1/F2, il lettore cerca la descrizione breve e la cella Fido allineata. Con descrizioni ripetute o legame incompatibile omette il testo esteso. Il testo del Tipo BMB appartiene invece a Elenco. |
| Scelta del fido | Nella sessione conservare il primo completo (numero, descrizione, importo). Fra parziali preferire numero, rapporto, completezza e infine ordine iniziale. Per il medesimo fido confrontare le confidenze. Tra sessioni partire dall’ultimo identificato e completarlo solo con letture compatibili. |

## Correzioni, conseguenze e limiti

Nel client e in Dati estratti l’ultima correzione confermata per `pef:<numero>` prevale anche dopo nuove inferenze. Il dato estratto resta disponibile per confronto e ripristino. Una lettura successiva discordante genera un avviso nel riepilogo e all’export. Bozze e conferme persistono nel [recupero](0039-recupero-sessioni.md). Per le righe storiche la chiave resta l’NDG normalizzato. L’NDG identificativo e le righe senza NDG sono esclusi dalla modifica.

La guida locale della sessione può ancora suggerire una vista già acquisita altrove. Il riepilogo della pratica considera tutte le sessioni ammesse. Omonimi fra scatti ed errori già interni a una riga restano rischi da verificare sul gestionale.

[Guida](../navigazione-edge.md) · [Soggetti](../../tests/test_subject_tuples.py) · [Fidi e sessioni](../../tests/test_practice_across_sessions.py) · [Correzioni](../../tests/test_data_table_tab.py) · [Export](../../tests/test_practice_export.py)
