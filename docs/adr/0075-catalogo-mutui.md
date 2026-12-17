# 0075 — Catalogo sintetico riproducibile per il percorso mutui

Proposta del 17 dicembre 2026. Integra [0073](0073-grafo-mutui-e-desktop.md) e [0074](0074-chiusura-data-entry.md).

## Problema

I 48 casi associati alle catture ripetevano dodici famiglie operative. Le applicazioni ricostruivano parte dei dati in JavaScript. Era difficile distinguere un errore didattico da una divergenza accidentale fra nota, fascicolo, condizioni, garanzie e matrice.

## Decisione

Versioniamo [366 esercizi](../../bper-emulator/README.md#catalogo-dei-366-esercizi) con i dati iniziali, le fonti e destinazioni, le difformità intenzionali e i risultati attesi. Ogni pratica usa un seme derivato dalla versione, dal seme della pubblicazione e dal proprio progressivo. Il generatore calcola gli importi in centesimi. Un controllo rilegge i legami e le formule e confronta i file rigenerati byte per byte.

Il simulatore legge il medesimo JSONL per HTTP ed esportazione autonoma, controllandone versione, numero di righe e impronta SHA-256. La sessione modifica una copia. Le risposte sono visibili nella guida per l’autoverifica. Il browser costruisce la matrice dai valori del modulo. I test confrontano il risultato visualizzato con le risposte registrate.

## Conseguenze

Le nuove pratiche sono ricercabili nel percorso F3. Il catalogo SQLite per OCR conserva la propria numerazione. La cattura e l’indice delle immagini usano esplicitamente le 48 chiavi del lotto preesistente. I file storici e le loro ripartizioni rimangono invariati. Una nuova acquisizione richiederà un lotto distinto per conservare la provenienza delle immagini.

La pubblicazione occupa circa 6 MB e si carica una volta per server. Dopo la rigenerazione occorre riavviarlo. I pesi e le regole sintetiche vanno riesaminati insieme alle fonti a ogni revisione. Restano esclusi dal catalogo i dati personali dei filmati.
