# Simulatore fedele a PEF 3.0 e PEF 2.0 — specifica

Data: 28/11/2026. Fonte dei fatti: la guida a PEF (capitoli 2-4 e 8), che cita archivio, video e la risposta della referente del 27/11/2026.

## Problem Statement

Il simulatore serve a provare l'edge-agent senza la banca. Oggi in più punti mostra qualcosa che la banca non mostra, o non mostra qualcosa che la banca mostra:

- il database predefinito contiene un tipo di pratica inventato (BPS) e non contiene le pratiche da mediatore (BMM);
- le pratiche calibrate sull'archivio includono combinazioni di tipo, evidenza, stato e fase mai osservate, e ne mancano di osservate;
- la nota della richiesta ha lo stesso modello per ogni pratica, mentre nella banca il modello c'è solo nelle pratiche Bstore;
- la cella Evidenze ha un solo tooltip, mentre nella banca ogni segno ha il suo; le icone della cella sono estratte a sorte;
- la casella di selezione compare sulle righe sbagliate;
- le due voci che aprono la pratica la aprono allo stesso modo;
- la scheda «Note a Istruttoria», che si può scambiare per la nota della richiesta, non si apre;
- testata, legenda e filtri sono fissi o assenti.

Chi prova l'edge-agent sul simulatore non incontra quindi i casi che lo mettono in difficoltà sul vero applicativo, e ne incontra altri che non esistono.

## Solution

Il simulatore mostra, per ogni tipologia di pratica osservata, ciò che la banca mostra: stessi codici, stessi tooltip, stessa nota, stessi pulsanti, stesse pagine. Ogni tipologia osservata ha una pratica con un nome stabile e un test che ne fissa l'aspetto. Ciò che è solo un'ipotesi resta dichiarato come tale nel codice.

## User Stories

1. Come sviluppatore dell'edge-agent, voglio una pratica del simulatore per ogni tipologia osservata, così provo la lettura dei campi su tutti i casi reali.
2. Come sviluppatore, voglio che il database predefinito contenga solo tipi di pratica esistenti, così un risultato sul simulatore vale per la banca.
3. Come sviluppatore, voglio che ogni combinazione di tipo, evidenza, stato e fase del simulatore sia una osservata, così non taro l'agent su casi inesistenti.
4. Come sviluppatore, voglio che la nota di una pratica Bstore abbia il modello completo e quella di una pratica standard o da mediatore sia testo libero, così il campo della nota è provato nelle due forme.
5. Come sviluppatore, voglio un tooltip per ogni segno delle Evidenze, così verifico che l'agent legga quello di B e non quello di V.
6. Come sviluppatore, voglio che le icone della cella Evidenze seguano i dati della pratica, così la riga è coerente con la pratica.
7. Come sviluppatore, voglio la casella di selezione sulle righe dove la banca la mostra, così le colonne dell'elenco sono dove l'agent le troverà.
8. Come operatore di prova, voglio che «Avvia Lavorazione» apra la pratica in lavorazione e «Visualizza Pratica» in visualizzazione, così il gesto è quello reale.
9. Come sviluppatore, voglio la scheda «Note a Istruttoria» con una nota che comincia come quella della richiesta, così provo che l'agent non le confonda.
10. Come sviluppatore, voglio che la testata vari da pratica a pratica come nella banca, così il testo attorno a Filiale relazione è realistico.
11. Come operatore di prova, voglio aprire la Legenda Icone e i filtri delle colonne, così le finestre che coprono l'elenco esistono anche qui.
12. Come responsabile del progetto, voglio che ogni test del simulatore giri su Modal, compresi quelli nel browser, così nessuna modifica resta senza una prova eseguita.

## Implementation Decisions

- **Tipologia.** Una tipologia è una combinazione osservata di: codice Tipo, Tipo Pratica in testata, evidenze, stato, fase. Le tipologie osservate sono quelle delle 18 pratiche di addestramento e controllo, più gli stati visti solo nei video (In Attesa, Sospesa). Nessuna pratica di test guida una scelta.
- **Dati veritieri.** Vuol dire vocabolario e combinazioni reali. Le pratiche inventate restano inventate: nessun nome, NDG o importo reale entra nei profili.
- **Ogni correzione sta dove il valore nasce**: nel seme del database, nei profili calibrati, o nella pagina che lo disegna. La verità del simulatore si aggiorna insieme.
- **Ipotesi dichiarate.** La regola della casella («oltre l'Istruttoria»), l'icona della scheda secondo il modo e il fumetto delle righe abbandonate entrano come scorciatoie commentate, con il limite e la condizione per sostituirle.
- **La pratica di riferimento non cambia**: le nove viste di cattura restano come sono, perché sono tarate sulle schermate reali.
- **Un cambio al seme** aumenta la versione dello schema, come già previsto.
- **Una chiave nuova nei profili** passa dal validatore della forma e da entrambi gli insiemi di profili.
- **Modo di apertura**: la voce del menu decide il modo; l'indirizzo della pagina resta un modo per forzarlo.

## Testing Decisions

- Un buon test qui afferma ciò che la pagina o il dato mostra per una tipologia, non come ci arriva.
- **Dati e verità**: test Python sui profili, sul seme e sulla verità, come quelli che esistono per i profili calibrati.
- **Pagine**: test nel browser, come quelli che esistono per le pagine PEF. Oggi non sono mai stati eseguiti: prima di tutto si rendono eseguibili su Modal e se ne registra l'esito di partenza.
- **Tipologie**: un test per tipologia, parametrizzato sulle pratiche con nome stabile.
- Tutti i test girano su Modal. In locale non si esegue nulla.
- Un test esistente che fissa un fatto vecchio (tipo inventato, pratica approvata senza fase, un solo tooltip) cambia solo con la decisione scritta.

## Out of Scope

- Scheda Privati e pagina BSpace: facoltative per decisione del 28/11/2026.
- Dettaglio fido in modifica, visto solo nella vecchia PEF 2.0 da sola.
- Tipi di pratica diversi dai tre mutui, di cui non conosciamo il codice.
- Stato Respinta e fasi Preistruttoria, Valutazione, Completamento nelle righe: codici mai visti.
- Nuovi prototipi del riconoscitore di pagine.

## Further Notes

- Le prove dal vivo dell'edge-agent sul simulatore hanno bisogno dello schermo di questo PC e non possono girare su Modal: restano una verifica a parte.
- Le domande ancora aperte con l'operatore sono nel capitolo 9 della guida.
