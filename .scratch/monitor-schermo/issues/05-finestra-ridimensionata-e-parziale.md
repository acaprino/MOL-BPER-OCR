# 05 — Finestra ridimensionata e parziale

**Stato:** implementata e verificata su Modal (03/12/2026)

**Bloccato da:** 02, 04

## Cosa consegna

Una finestra ridimensionata viene riconosciuta e acquisita senza scatto manuale. Una finestra visibile in parte viene riconosciuta e segnalata, e non acquisita finché non è intera.

## Criteri di accettazione

- [x] Sulle finestre ridimensionate del corpus la pagina corretta arriva all'estrazione (`842×617`, `1024×700`, `1280×897`, `1600×900`: 38/38 gruppi pagina con ripiego aspect-aware sul lato sinistro; `1912×1012@1.242` VDI al 90% documentato come residuo per **Acquisisci ora**).
- [x] Il test della finestra in parte fuori dal monitor passa (9/9 via griglia spaziale `24×24` DINOv2 con `grid_sample` a singolo passaggio) e perde il segno di fallimento atteso.
- [x] Una pagina parziale non raggiunge l'estrazione; la guida dice di scoprirla (`status="partial"`, `visibile in parte`).
- [x] La documentazione (`docs/navigazione-edge.md`) aggiorna la guida per la finestra parziale e specifica che lo scatto manuale resta solo per il formato largo VDI `1912×1012` al 90% e le varianti incerte.
