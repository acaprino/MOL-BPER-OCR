# 0069 — Lotto 01 come test di robustezza nel ciclo DINOv3

- **Stato:** Accettato
- **Data della decisione:** 2026-12-16
- **Integra:** [0044](0044-corpus-emulatore-hd.md), [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) e [0068](0068-corpus-genai-multi-applicativo.md)

La [0077](0077-desktop-multiapp.md) aggiorna la collocazione fisica e gli identificativi. I campioni descritti qui restano riservati alla robustezza.

## Contesto

Il proprietario richiede che le 100 schermate accettate del lotto 01 siano
versionate come set di test e disponibili insieme agli altri dati di training.
Servono a distinguere gli errori legati alle cornici dagli scambi fra PEF e
programmi estranei. Le 46 pratiche PEF del lotto sono tutte presenti in
`emulator-shapes-train-v1/pratiche.csv` con ruolo `addestramento`.

## Decisione

1. Conservare [desktop-multiapp (serie v1, ex genai-desktop-v1)](../../data/desktop-multiapp/README.md) in Git e
   replicare manifest e PNG sotto la stessa radice sul volume `ocria-nano-train`.
   Il manifest contiene solo le accettate. Le pratiche mantengono il proprio
   ruolo di origine. `uso=test_robustezza` descrive l'impiego dei desktop.
2. Eseguire la verifica dopo la scelta del candidato. Congelare pesi, soglie
   ed esempi prima di leggere le immagini. Misurare separatamente il riconoscimento
   di PEF e pagina sulle 40 B e 6 A e le false accettazioni PEF sui 24 terminali
   e sui 30 distrattori. Usare l'intero desktop, senza fornire il riquadro atteso.
3. Limitare a questa versione due eccezioni alla 0068. Il riquadro B a ±10 coincide
   con i pixel nativi in tutte le 40 immagini. A ±35 cambierebbe in 38 casi.
   Si conserva il riquadro effettivo. Per le 29 immagini il cui strumento non
   espone l'identificativo del modello, registrare lo strumento e `modello=null`.
   Restano disponibili le impronte delle immagini e dei prompt archiviati.
4. Tenere separati i risultati di robustezza su pratiche note da quelli del test
   nativo su pratiche indipendenti. Nessuna immagine di questo lotto entra nel fit,
   nella calibrazione, nei riferimenti dei vicini, nei dataset OCR o LiLT o nella
   verifica della fase. Rimangono fermi i vincoli sui dati reali e sulle pratiche
   di ruolo `test` dell'[ADR 0027](0027-ogni-pratica-ha-un-ruolo.md).

## Alternative e verifica

Inserire le schermate nei corpus nativi confonderebbe la provenienza e altererebbe
i risultati già pubblicati. Lasciarle soltanto in `outputs/` impedirebbe di
riprodurre il confronto da un nuovo checkout.

Alla pubblicazione sono state confrontate le impronte SHA-256 dei 100 PNG e del
manifest tra PC e volume. Per una nuova esecuzione verifica le impronte, il numero
di esempi per modalità e l'assenza degli scarti. Registra commit e hash del
manifest nel rapporto di valutazione. Una modifica ai dati richiede una nuova
versione del set.
