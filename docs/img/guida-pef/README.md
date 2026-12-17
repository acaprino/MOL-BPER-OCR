# Immagini della guida a PEF

Ritagli di schermate reali per [`guida-pef.md`](../../guida-pef.md). Ognuno è un pezzo dell'originale con nomi, NDG, importi, numeri di rapporto, testi di nota e nomi del personale coperti da un riquadro grigio pieno. Gli originali non sono modificati.

Sorgenti: **R** = [`data/fonti/2026-11-27-referente/`](../../../data/fonti/2026-11-27-referente/README.md) (numero del file), **A** = `data/dataset/pratiche/<pratica>/<schermata>.png`.

| Immagine | Sorgente | Coperto |
|---|---|---|
| `bspace-procedure` | R 02 | nulla da coprire |
| `menu-riga` | R 01 | nulla: ritaglio del solo menu |
| `casella-richiedi-stampe` | R 03 | NDG, nome, importo |
| `filtro-tipo`, `filtro-stato`, `filtro-fase` | R 04, 05, 06 | nulla: ritaglio della sola finestra |
| `filtro-evidenze` | R 07-10, affiancati | nulla |
| `legenda-icone` | R 11-15, affiancati | nulla |
| `tooltip-tipo-bmm` | R 17 | importo |
| `tooltip-evidenze-bm` | R 16 | matricola in Assegnata |
| `tooltip-evidenze-v` | R 18 | matricola in Assegnata |
| `tooltip-evidenze-bc` | R 19 | nulla |
| `tooltip-evidenze-b` | A 51350695/elenco-03 | nulla |
| `tooltip-tipo-bmb`, `tooltip-tipo-bms` | A 52062600/elenco-02, 52068422/elenco-02 | importo |
| `tooltip-fido-m-consap`, `tooltip-garanzia-consap-dr-bis`, `tooltip-garanzia-ipoteca` | A 51350695/gestione-fidi-02, -03, -04 (ingranditi) | rapporto, importi. Resta l'NDG del Fondo di garanzia, che è un'istituzione |
| `colonne-estese` | A 51350695/elenco-02 | NDG, nome, matricola in Assegnata |
| `elenco-soggetti-dieci-colonne` | A 52032077/soggetti-01 | proponente, NDG e nome del richiedente. Resta la riga del Fondo di garanzia |
| `tooltip-intestazione-assegnata` | R 26 | nulla |
| `casella-per-stato-e-fase` | A 52062600, 52068422, 51849993, 52080223 (`elenco-01`), impilati | NDG, nome, importo |
| `linguetta-modo` | A 51350695/gestione-fidi-01 (ingrandito) e R 20 | nulla |
| `testata-evidenze-cronometro` | R 22 | nulla |
| `gestione-fidi-non-bstore` | R 20 | operatore, istruttore, proponente, NDG e nome, rapporto, importi, garanti |
| `gestione-fidi-fondo-pagina` | R 21 | rapporto, importi, garanti |
| `gestione-fidi-bstore-lavorazione` | A 51350695/gestione-fidi-01 | come sopra |
| `navigatore-richiesta` | R 24 | come sopra |
| `elenco-soggetti-richiesta` | R 25 | operatore, istruttore, proponente, NDG e nomi dei soggetti |
| `note-da-richiesta` | R 28 | operatore, istruttore, proponente, NDG e nome, autore e testo della nota, deliberante |
| `note-a-istruttoria` | R 29 | come sopra |

**Aggiungere un'immagine.** Prima si ritaglia, poi si copre; il riquadro è pieno, mai una sfocatura. Ogni immagine nuova si guarda a schermo intero prima di salvarla nel repository. Nessuna schermata di una pratica di test ([ADR 0027](../../adr/0044-corpus-emulatore-hd.md#adr-0027)).
