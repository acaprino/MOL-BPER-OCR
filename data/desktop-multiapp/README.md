# Desktop sintetici multiapplicativi (`desktop-multiapp` · 200 schermate, v1 + v2)

[Immagini (`v1-001..100`, `v2-001..100`)](immagini/) · [Manifest unificato (200 righe)](manifest.jsonl) · [Indice visivo interattivo](indice.html) · [Rapporto serie v1](rapporto-v1.md) · [Decisioni serie v2](decisioni-v2.csv) · [Indice dei dati](../README.md)

Raccolta unificata dei **200 desktop sintetici multiapplicativi** di verifica della robustezza di DINOv3 (contenitori, finestre non massimizzate, programmi Office, terminali 5250 e distrattori con lessico bancario), ottenuta consolidando in un'unica directory le due serie complementari:
- **Serie `v1` (`immagini/v1-001.png`–`v1-100.png`, `lotto="v1"`)** — **Lotto 01 GenAI / Nano Banana** ([ADR 0068](../../docs/adr/0068-corpus-genai-multi-applicativo.md), [ADR 0069](../../docs/adr/0069-test-robustezza-desktop.md), [rapporto](rapporto-v1.md)): 40 pagine PEF native incollate 1:1 in cornici generate (Modalità B: browser, Citrix, RDP, PWA), 6 PEF ridisegnate (Modalità A), 24 terminali 5250 sintetici (Modalità C) e 30 distrattori Word/Excel/Outlook/PDF/Esplora file/siti/desktop vuoti (Modalità D). *(Sul volume Modal `ocria-nano-train`, `/recvol/genai-desktop-v1/` replica questa serie `v1` con `file_lotto = immagini/001.png..100.png` e gli stessi 100 SHA-256).*
- **Serie `v2` (`immagini/v2-001.png`–`v2-100.png`, `lotto="v2"`)** — **Lotto 02 Chromium multiapplicativo** ([ADR 0072](../../docs/adr/0072-bordi-e-dettagli-pef.md), [decisioni](decisioni-v2.csv), icone [Lucide](LICENZA-LUCIDE.txt)): 100 render HTML/Chromium nativi con 16 pagine PEF di catalogo (`Elenco`, `Soggetti`, `Fidi`, `Note`), 4 pagine PEF fuori catalogo (`Home` e `Ricerca`, `pagina="pef_altra"`, `scatto_pef_atteso=false`), 18 Word, 18 terminali 5250, 8 Excel, 6+6 Outlook/PDF, 5+5 Teams/Esplora file, 4+4 terminale/intranet e 3+3 Calendario/PowerPoint.

---

## Composizione complessiva (200 PNG, 200 SHA-256 univoci)

| Serie (`lotto`) | Famiglia / Modalità | PNG | Scatto PEF atteso | Cosa misura |
|---|---|---:|---|---|
| `v1` (Lotto 01) | Modalità **B** · PEF nativa 1:1 in cornice generata | 40 | Pagina del catalogo | Riconoscimento pagina tra browser, Citrix, RDP e PWA |
| `v1` (Lotto 01) | Modalità **A** · PEF ridisegnata | 6 | Applicativo / pagina *(testo alterato)* | Robustezza visiva globale separata dalla modalità B |
| `v1` (Lotto 01) | Modalità **C** · Terminali 5250 sintetici | 24 | Nessuno | Falsi positivi PEF su schermi terminale AS/400 simulati |
| `v1` (Lotto 01) | Modalità **D** · Office, PDF, OS, siti, desktop vuoti | 30 | Nessuno | Falsi positivi PEF anche in presenza di termini bancari |
| `v2` (Lotto 02) | Modalità **B** · PEF `Elenco`, `Soggetti`, `Fidi`, `Note` | 16 | Pagina del catalogo | Inquadratura, visibilità e bordi finestra (libera, affiancata, massimizzata) |
| `v2` (Lotto 02) | Modalità **B** · PEF `Home` e `Ricerca` (`pef_altra`) | 4 | Nessuno | Rifiuto delle viste PEF fuori catalogo di acquisizione |
| `v2` (Lotto 02) | Modalità **C** · Terminali 5250 Chromium | 18 | Nessuno | Rifiuto sessioni 5250 simulate in HTML |
| `v2` (Lotto 02) | Modalità **D** · Word (18), Excel (8), Outlook (6), PDF (6), Teams (5), Esplora file (5), Terminale/Intranet (8), Calendario/PPT (6) | 62 | Nessuno | Rifiuto programmi aziendali in cornici desktop native |
| **Totale** | **200 desktop multiapplicativi (`v1` + `v2`)** | **200** | **62 PEF catalogo/A + 138 scarti** | **0 sovrapposizioni SHA-256 tra `v1`, `v2` e gli 800 PNG di `mutui-desktop-v1`** |

---

## Regole di utilizzo e comandi di verifica

1. **Mai usare per training, taratura o OCR/LiLT.** Tutte le pratiche PEF usate in `v1` (46) e `v2` (20) provengono dal gruppo `addestramento` del simulatore (nessun dato o pixel reale dei clienti). Queste 200 schermate sono **escluse** da `mutui-desktop-v1/examples.jsonl`, dal fit dei pesi, dalla scelta delle soglie e dalla banca degli esempi dei vicini; i loro punteggi vanno sempre tenuti separati dal test cieco su pratiche indipendenti.
2. **Misura automatica con `tools.train_screen_head`:** il comando `measure` legge direttamente l'intero set da 200 immagini (riportando sia il totale sia i sotto-riepiloghi separati `lotto_v1` e `lotto_v2`), oppure una singola serie tramite `--lotto v1` o `--lotto v2`:

```bash
# Misura completa sui 200 desktop (con breakdown automatico lotto_v1, lotto_v2 e window_state)
python -m tools.train_screen_head measure --head <esito>/screen-head-patch.json --lot data/desktop-multiapp --out outputs/measure-multiapp.jsonl

# Misura isolata sulla sola serie v1 (Lotto 01, 100 PNG) o v2 (Lotto 02, 100 PNG)
python -m tools.train_screen_head measure --head <esito>/screen-head-patch.json --lot data/desktop-multiapp --lotto v1 --out outputs/measure-v1.jsonl
python -m tools.train_screen_head measure --head <esito>/screen-head-patch.json --lot data/desktop-multiapp --lotto v2 --out outputs/measure-v2.jsonl
```

3. **Campi principali di `manifest.jsonl`:**
   - `lotto` (`"v1"` o `"v2"`), `file` (`immagini/v1-001.png`..`immagini/v2-100.png`), `file_lotto` (`immagini/001.png`..`100.png` per confronto 1:1 con `/recvol/genai-desktop-v1/` su Modal), `sha256`, `dimensione`;
   - `modalita` (`A`–`D`), `applicativo`, `pagina`, `vista`, `sottopagina` (`home`/`ricerca` in `v2`), `fase`, `scatto_pef_atteso`;
   - `pratica_emulatore`, `ruolo_pratica`, `container`, `container_verificato`, `window_state`, `ui_scale`, `aspect_ratio`, `window_box`, `viewport_box`, `testo_affidabile`, `provenienza`, `strumento`, `modello`, `uso`.
