# Lotto multiapplicativo 02 · 100 desktop sintetici

[Indice visivo](indice.html) · [Manifest](manifest.jsonl) · [Decisioni sui singoli fotogrammi](decisioni.csv)

Sono 100 PNG nuovi, prodotti in Chromium a risoluzione nativa. Il numero 02 identifica questa raccolta multiapplicativa e non identifica il lotto di valutazione dell’ADR 0071.

| Famiglia | Quantità | Scatto atteso |
|---|---:|---|
| PEF Elenco, Soggetti, Fidi, Note | 16 | Pagina del catalogo |
| PEF Home e Ricerca | 4 | Nessuno |
| Word | 18 | Nessuno |
| AS/400 · terminale 5250 | 18 | Nessuno |
| Excel | 8 | Nessuno |
| Outlook, lettore PDF | 6 + 6 | Nessuno |
| Teams, Esplora file | 5 + 5 | Nessuno |
| Terminale generico, intranet | 4 + 4 | Nessuno |
| Calendario, PowerPoint | 3 + 3 | Nessuno |

**Origine.** Le 20 pagine PEF provengono dal simulatore, con 20 pratiche sintetiche del gruppo di addestramento. L’immagine dell’area applicativa coincide pixel per pixel con il render originario. Il primo controllo è 1912 × 1012. Le cornici, gli altri programmi e i contenuti Office e 5250 sono simulazioni HTML con dati fittizi. Word e AS/400 rimangono classi candidate per il futuro. Nessuna registrazione bancaria è stata copiata nel lotto. Le icone sono di [Lucide](LICENZA-LUCIDE.txt).

**Utilizzo.** Ogni riga contiene percorso, applicativo, pagina, vista, pratica se presente, forma della finestra, dimensioni, rettangoli, scatto atteso, SHA-256 e pHash. Le coordinate sono pixel del desktop, da sinistra e dall’alto, con estremi destro e inferiore esclusi. La modalità B indica PEF nativa in cornice, C il terminale simulato e D gli altri programmi. Home e Ricerca hanno pagina `pef_altra` e sottopagina distinta. Il campo `uso` propone 71 esempi di addestramento, 13 di validazione e 16 di controllo. Le partizioni non separano i modelli grafici degli applicativi. Le pratiche PEF rimangono nel gruppo originario. Poiché il lotto è stato esaminato, per una prova cieca servono altre scene e pratiche tenute da parte. Il manifest è leggibile da `tools.train_screen_head measure`. Non è stata addestrata una nuova testa.

**Controlli.** 100 SHA-256 distinti, nessuna coppia a distanza pHash minore o uguale a quattro. Su un fotogramma alla volta il router distribuito ha riconosciuto tutte le 16 pagine di catalogo. Dopo inquadratura e controllo di visibilità, 15 accettate, una bloccata (015, Nota, finestra massimizzata con pannello a destra e barra di stato). Tutti gli 84 fotogrammi da ignorare sono stati esclusi. Su finestre libere 6/6, affiancate 4/4 e massimizzate 5/6. La misura riguarda la decisione statica. Stabilità nel tempo e OCR sono misure separate.
