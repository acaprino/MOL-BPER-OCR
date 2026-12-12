# 02 — Tipologie reali

**Bloccato da:** 01

## Cosa consegna

Il database predefinito e i profili calibrati contengono solo tipi e combinazioni osservati; ogni tipologia osservata ha una pratica con nome stabile e un test.

## Criteri di accettazione

- [x] Il tipo inventato BPS non esiste più; BMM è nel database predefinito con il tooltip «BPI Mutui Mediatori Creditizi».
- [x] ~~Ogni combinazione … è una delle osservate~~ → sostituito il 28/11: le pratiche inventate rispettano le regole che l'archivio prova (evidenza B* ⇒ BMB; mediatore ⇒ BMM o BM; solo i tipi reali). Le combinazioni non osservate restano: l'archivio ha solo 3 pratiche in lavorazione.
- [x] Le combinazioni osservate e oggi mancanti (BM abbandonata in Istruttoria, BMS in Proposta, BMS approvata, B in Delibera) hanno una pratica.
- [x] Un test per tipologia afferma codice e tooltip del Tipo, evidenze, stato, fase e Tipo Pratica in testata.
- [x] La pratica di riferimento e le sue nove viste non cambiano.

## Esito

Fatto il 28/11/2026, non ancora in git.

- Seme versione 9: BPS tolto; lo slot delle 8 pratiche `i % 8 == 7` è un mutuo tramite mediatore (4 BMM, 4 BMB con BM), fido M.FOND.PRIVATI e ipoteca. Le altre 56 pratiche `sim-…` restano identiche (istantanea: righe e note uguali).
- 13 pratiche `tip-01`…`tip-13`, una per tipologia osservata; database da 64 a 77 pratiche.
- Prodotto: chiave (codice, tipo pratica), perché BMB va con due tipi.
- Pensionati: sim-008/032/040/056 (ora mutui da 20+ anni) sostituiti da sim-023/031/034/050.
- generated-set-01: tolti gli 8 prestiti BPS (restano 32); minimi di copertura adeguati, test «almeno 8 senza garanzia» tolto (nessun mutuo reale è senza garanzia).
- generated-set-02: BMM con il nome lungo.

Test su Modal: Python 1495 passati, 22 saltati, 1 fallito (il noto del classificatore); browser 214 su 216 (i 2 noti del carattere), i 18 test nuovi di tipologia passano. I test sono stati scritti prima del codice, ma non visti fallire su Modal prima della modifica.
