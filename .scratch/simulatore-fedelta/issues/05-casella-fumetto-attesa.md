# 05 — Casella fumetto attesa

**Bloccato da:** 02

## Cosa consegna

La casella di selezione sta sulle righe dove la banca la mostra e abilita RICHIEDI STAMPE; le righe abbandonate hanno il fumetto; esiste lo stato In Attesa.

## Criteri di accettazione

- [x] La casella c'è sulle righe approvate e su quelle in lavorazione in Proposta o Delibera; manca sulle abbandonate in Istruttoria e in Verifica Preliminare.
- [x] La regola è una scorciatoia commentata: dice che regge su 18 righe dell'archivio e quale fotogramma la sostituirebbe.
- [x] Con una casella spuntata RICHIEDI STAMPE è pieno, altrimenti grigio.
- [x] Dopo il codice ABB c'è il fumetto.
- [x] Elenco, verità e misure dei caratteri usano la stessa regola.
- [x] Almeno una pratica è In Attesa (ATT).

## Esito

Fatto il 28/11/2026 (seed 12, tip-14 ATT; list.js selectable; truth has_checkbox). Nove test nel browser; due test vecchi adeguati alla regola. L'impatto sulla geometria: 5 pratiche cambiano righe nella verità (decima modifica della fotografia). La casella stava sotto la cella ABI: la sua cella ora sta sopra.
