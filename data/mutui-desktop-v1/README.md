# Mutui desktop v1 · 800 monitor nativi

[Atlante](../processo-mutui-v1/indice.html) · [Manifest delle schermate](manifest.jsonl) · [Input del trainer](examples.jsonl) · [Percorso con esempi](../../docs/processo-mutui.md)

I PNG sono catture Chromium dell’[emulatore](../../bper-emulator/README.md) con contenitore e desktop sintetici. Le riprese e le schermate storiche hanno fornito struttura, voci, stati, condizioni e configurazioni delle finestre. Nomi, identificativi, testi dei documenti e valori nelle nuove immagini sono inventati. Un riferimento al filmato è una fonte di ricostruzione e non identifica il soggetto simulato. Non ci sono fotogrammi dei clienti nel lotto.

## Composizione

| Gruppo | Pratiche sintetiche | PNG | Uso |
|---|---|---:|---|
| addestramento | mutui-001–024 | 399 | Fit e sviluppo |
| validazione | mutui-025–036 | 201 | Confronto delle varianti e taratura |
| controllo | mutui-037–048 | 200 | Test separato del candidato fissato |
| Totale | 48 pratiche in 12 famiglie | 800 | 81 nodi, 20 etichette di applicativo o servizio |

La separazione avviene per pratica, compresi i negativi dello stesso gruppo. Ogni gruppo comprende tutte e sei le classi della testa. Si tratta di esercizi dello stesso simulatore. Un risultato sul controllo sintetico non equivale a una stima delle prestazioni sulla banca reale.

- **726** schermate del processo. 540 operative, 117 di supporto e 69 di fasi successive. Fra queste ultime ci sono 36 schermate FICS su nove viste e quattro casi.
- **74** schermate esterne, incluse 48 simulazioni Word. Nelle altre compaiono anche strumenti usati per il lavoro, qui in un contesto differente.
- **284** target positivi per le nove viste dell’attuale client. 72 Elenco, 48 Soggetti, 68 Fidi, 96 Note tra compatte ed espanse. La successiva verifica di completezza della nota resta indipendente. Le altre classi sono 88 `pef_altra` e 428 `estraneo`. Q-Task può essere nel processo pur essendo estraneo al catalogo PEF.
- 11 risoluzioni di monitor, tra 1280 × 960 e 2560 × 1440, con scala 1. 268 finestre libere, 267 massimizzate, 134 affiancate e 131 con pannello laterale. Le 67 finestre di riferimento hanno area contenuto 1912 × 1012 su monitor 1920 × 1080. Le barre, i temi e gli involucri sono simulati in HTML a dimensione nativa. Nessuna immagine è stata scalata per produrre una nuova geometria.

## Come leggere una riga

| Campi | Significato |
|---|---|
| `id`, `file`, `sha256`, `dimensione` | Chiave stabile nel lotto, percorso relativo, impronta dei byte e dimensioni native [larghezza, altezza]. |
| `nel_processo`, `ruolo`, `applicativo_esatto`, `applicativo_sottostante` | Contesto e primo piano. Una finestra Q-Task può coprire un documento. `applicativo` conserva anche il valore comune `pef` per compatibilità. |
| `grafo`, `step_grafo`, `archi_uscenti`, `percorso` | Nodo, alternative possibili prima di applicare i vincoli e indirizzo relativo del caso riproducibile nel simulatore. |
| `caso_generatore`, `pratica_emulatore`, `tipo`, `tipologia` | Gruppo della generazione, eventuale pratica associata, canale e scenario. Le viste estranee hanno pratica nulla. |
| `stato`, `fase`, `stato_qtask`, `stato_vista` | Stato e fase PEF, stato incarico e variante visiva. I primi tre sono il contesto noto della pratica, anche dove il campo non è visibile. |
| `classe_head`, `scatto_atteso` | Obiettivo del classificatore PEF e appartenenza alla serie di viste da acquisire. Uno scatto reale richiede anche stabilità, visibilità e pratica ammessa. |
| `window_box`, `viewport_box`, `foreground_box` | Finestra, contenuto e riquadro di primo piano. Coordinate in pixel del monitor [sinistra, alto, destra esclusa, basso escluso]. In assenza di finestra modale localizzata, il primo piano coincide con il contenuto. |
| `container`, `window_state`, `tema`, `ui_scale` | Tipo di involucro, disposizione della finestra, tema esterno, fattore di scala. |
| `campi_dom`, `testo_affidabile` | Indizi sui campi esposti dal DOM esterno della pagina. Un controllo del punto centrale non garantisce leggibilità o completezza. Esclusi gli usi come trascrizioni OCR e LiLT. |
| `fonte_forma`, `riferimenti`, `video_scenario` | Pagina, contesto o simulazione, riscontri temporali o file storici, eventuale filmato della variante. Per le ricostruzioni senza fonti il riferimento resta vuoto. |
| `split`, `uso` | Vincolo per pratica e utilizzo previsto. |

## Riprodurre il lotto

Usare il server locale predefinito senza opzioni di archivio, Playwright e Chromium. La versione usata per questo lotto è 156.0.8078.79. La cartella di destinazione deve essere nuova. Con il server attivo, dalla radice del progetto si esegue in un secondo terminale il comando seguente.

```bash
node bper-emulator/capture_mutui.cjs outputs/mutui-desktop-riproduzione
```

`CHROME_PATH` seleziona l’eseguibile. `PLAYWRIGHT_MODULE` seleziona il modulo Node. `BPER_TEST_URL` ammette il simulatore locale. Il controllo verifica pratica e nodo attivi, geometrie e presenza dei dettagli nelle viste PEF. Su un altro sistema operativo, font e versione del browser possono cambiare il digest.

Per adottare una nuova revisione, versionare insieme tutti i PNG e il relativo `manifest.jsonl`. Dalla radice `python -m tools.index_mutui` rifiuta discrepanze tra file e manifest, duplicati, dimensioni errate, etichette incoerenti e nodi scoperti. Genera `examples.jsonl` con la disposizione `native_desktop`. Il modello riceve il monitor intero. I rettangoli sono obiettivi di addestramento. [Istruzioni DINOv3](../../src/training/README.md) · [ADR 0073](../../docs/adr/0073-grafo-mutui-e-desktop.md)
