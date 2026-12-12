# Numeri pratica per testare l’edge agent

## Prova del blocco su Windows

Usa **99000002** come prima pratica e **99000005** per il cambio pratica. Sono già disponibili nel simulatore standard. Nella schermata **Ricerca Pratica** usa il campo **N° PRATICA**.

| Numero pratica | Profilo | Prova |
|---|---|---|
| **99000002** | `sim-002`, surroga | Salto da Elenco Soggetti a Note da Richiesta lasciando Fidi da acquisire. |
| **99000005** | `sim-005`, prima casa con garanzia pubblica | Cambio di pratica dopo avere verificato la 99000002. |
| **99000006** | `sim-006`, acquisto con lavori | Controllo del percorso Elenco Soggetti → Fidi → Note, con due linee di credito. |

1. Avvia il [simulatore](../bper-emulator/README.md) e la cattura sul monitor che mostra PEF.
2. Apri [Elenco Soggetti della 99000002](http://127.0.0.1:8765/?practice=sim-002#4) e attendi che in **Mappa** compaia il numero pratica verificato.
3. Nella stessa scheda cambia il finale dell’indirizzo da `#4` a `#9`. Deve apparire **Cattura in pausa** a schermo intero prima che la vista Note entri in coda.
4. Premi **Verifica e riprendi** e mostra una testata leggibile. Per la prova di cambio pratica, apri poi il dettaglio della **99000005** e verifica che compaia di nuovo il blocco quando l’edge agent identifica il nuovo numero.

[Comportamento atteso del blocco](navigazione-edge.md#riprendere-dopo-un-blocco)

## Pratiche reali con ruolo storico `test`

Questi numeri identificano il gruppo di test storico nell’archivio. L’accuratezza del router DINOv3 si misura sul corpus HD dell’emulatore. [Registro delle pratiche](../data/dataset/pratiche.csv) · [Corpus HD](adr/0044-corpus-emulatore-hd.md)

```text
51027430  51531667  51772928  51792073  51800301
51886329  51997531  52022324  52060489  52102964
52136040  52186431  52196577
```
