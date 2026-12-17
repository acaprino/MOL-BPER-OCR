# 0074 — Separare le esercitazioni PEF dai casi di acquisizione

Proposta del 17 dicembre 2026. Integra [0073](0073-grafo-mutui-e-desktop.md).

## Problema

I 48 casi `mutui-…` rappresentano dodici famiglie con quattro varianti ciascuna. Le schermate native sono già associate a pratica, stato, vista e partizione. Modificare quei casi per riprodurre le eccezioni emerse dalle registrazioni renderebbe ambiguo il confronto con le acquisizioni originali.

## Decisione

Il [catalogo dichiarativo](../../data/processo-mutui/pratiche-pef.csv) alimenta `workflow().exercises`. La ricerca della sessione interattiva comprende anche queste pratiche. Le tabelle SQLite, `/api/practices.json`, `workflow().cases` e il manifesto di addestramento restano separati. Le prime 24 righe hanno video, intervallo ed esito. Le 24 varianti aggiuntive non ricevono un riferimento video artificiale.

La pratica ricostruita contiene dati di partenza sintetici. L’esito del filmato compare nella guida come riferimento. Il simulatore distingue fase e stato PEF, modalità di apertura e stato Q-Task. La sola consultazione V12 non produce un incarico. La corrispondenza tra quota e codice del Fondo è un dato dell’esercizio, senza valore di regola generale di concessione.

## Conseguenze

Una modifica resta nella sessione della pratica. Una nuova selezione riparte dai dati iniziali. Le azioni della guida consentono salti didattici. Le verifiche di sequenza usano invece i comandi della pagina. Report, sottopannelli, dialoghi e vista autonoma sono varianti di interfaccia. Prima di usarli come esempi DINOv3 occorre registrare le nuove viste, assegnare le pratiche alle partizioni e acquisirle secondo [0044](0044-corpus-emulatore-hd.md) e [0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md).

## Verifica

[Contratti dei dati](../../tests/test_pef_exercises.py), [interazioni nel browser](../../tests/browser/bper_exercises.cjs) e [ricerca nella sessione](../../tests/browser/bper_home_search.cjs). Il controllo degli esempi di addestramento confronta gli identificativi delle pratiche con il manifesto esistente.
