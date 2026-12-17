# 0028 — Decodifica geometrica di Fidi, Elenco e Soggetti

**Accettata il 2026-11-07 · Aggiornata il 2026-12-17**  
Assorbe 0026. Implementata in [training/evaluation.py](../../src/training/evaluation.py), condiviso con il lettore offline.

## Contesto

LiLT può trovare la tabella e assegnare una parola corretta alla colonna vicina. La sola geometria, invece, scambia icone per valori. Il decoder combina ruoli e allineamenti a seconda della tabella. Legge separatamente l’identità della testata `NDG: numero - nome` per evitare di prendere un soggetto della pagina.

## Regole e invarianti

- **Fidi.** `_fidi_cells` usa il numero predetto più alto nella prima riga visibile della tabella sinistra, anche F2 dopo scorrimento. Le cinque celle adiacenti sono centrate tra le rispettive intestazioni. Il primo intervallo parte dal numero, l’ultimo esclude la tabella di destra. Accettare il centro delle parole entro 0,9 altezze dal numero e prima della riga successiva, anche per testo a capo. Una cella senza parole resta vuota. Se la testata è incompleta o il numero non precede Rapporto, mantenere i ruoli del modello.
- **Soggetti.** `_subject_cells` parte dai marcatori numerici allineati a destra sotto NDG. Denominazione e Ruolo iniziano al bordo sinistro dell’intestazione e finiscono alla successiva. La tolleranza verticale è 0,75 altezze. Senza testata completa usare i ruoli predetti. La successiva [unione](0056-export-per-pratica-tra-sessioni.md) identifica la persona fra scatti.
- **Elenco.** `_list_columns` filtra i candidati LiLT nella tabella con ABI e Denom. Tipo, Stato, Fase, Creazione ed Evidenze devono essere entro un’altezza di parola dalla propria intestazione. Se manca, escludere solo parole entro due altezze da un’altra intestazione nota. Evidenze a destra conserva i candidati quando manca il titolo. La somiglianza minima 0,8 evita di riconoscere Importo come Tipo.

## Conseguenze e limiti

La metrica `strict-v6-table-columns` richiede il ricalcolo dei confronti precedenti, anche con predizioni identiche. Le soglie derivano da schermate revisionate e condividono i loro limiti. Cambi grafici, OCR errato e righe senza marcatore richiedono nuove verifiche. La geometria non recupera cifre mancanti.

[Misure del decoder](../ocr-lilt.md) · [Test di ricostruzione](../../tests/test_training_evaluation.py) · [Test desktop](../../tests/test_offline_extraction.py)
