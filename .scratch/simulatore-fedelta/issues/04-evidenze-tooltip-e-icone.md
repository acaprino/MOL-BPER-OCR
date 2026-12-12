# 04 — Evidenze tooltip e icone

**Bloccato da:** 02

## Cosa consegna

Ogni segno della cella Evidenze ha il suo tooltip e le icone seguono i dati della pratica.

## Criteri di accettazione

- [x] Il puntatore su B mostra «Origination BSTORE», su V «Prodotto Voucher», su BM «Origination BSTORE Mediatori», su BC «Origination BSTORE Comparatori».
- [x] Il campo del tooltip di B si legge solo dal segno B.
- [x] Graffetta, rombo, freccia ad anello e P cerchiata compaiono secondo i dati della pratica, non a sorte.
- [x] La geometria di fine scorrimento della verità conta gli stessi segni.

## Esito

Tooltip per segno fatto il 28/11/2026 (list.js `codeTooltips`; stato 3 solo per B; le prove dal vivo puntano la lettera
B). Test nel browser per B, V, BC, BM.

Icone legate ai dati: **rinviate**. Le righe viste da vicino sono 7 (6 schermate della referente e la pratica di
riferimento) e suggeriscono regole che non reggono tutte: P e fumetto con APP (P 3 su 3 APP, fumetto 2 su 3),
freccia ad anello con Bstore non BM, graffetta quasi sempre ma assente nella riga di riferimento, rombo in una sola
riga. Servono le righe dell'elenco delle 18 pratiche dell'archivio, lette con attenzione, prima di sostituire il sorteggio.

Icone legate ai dati fatte il 28/11/2026, lette sulle 18 righe di addestramento e controllo (list.js `markRule`, verità `evidence_slots`). Il rombo resta sorteggiato (4 su 18) e porta con sé la P; la freccia delle ABB è sorteggiata (3 su 5; il primo conto, 4 su 6, era sbagliato). Undicesima modifica dell'istantanea: 19 pratiche.
