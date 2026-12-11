# language: it
Funzionalità: Risoluzione delle letture da verificare prima di esportare

  Scenario: Una lettura che blocca l'export rimane visibile oltre gli ultimi cento esiti
    Dato che l'operatore ha acquisito una nota priva di una pratica verificabile
    Quando si completano cento altri scatti
    Allora la lettura rimane in Coda tra quelle da verificare

  Scenario: L'esclusione si applica al solo scatto selezionato
    Dato che l'operatore ha acquisito una nota priva di una pratica verificabile
    E c'è un'altra nota priva di una pratica verificabile
    Quando l'operatore esclude la prima lettura indicando un motivo
    Allora resta da verificare la seconda lettura

  Scenario: Dopo il riavvio l'Excel della pratica contiene la nota verificata
    Dato che l'operatore ha acquisito una nota priva di una pratica verificabile
    E ha acquisito le altre viste obbligatorie della pratica
    E ha riacquisito la nota della pratica con la testata leggibile
    Quando l'operatore esclude la prima lettura indicando un motivo
    E riapre la sessione
    Allora la lettura esclusa e il motivo sono recuperabili
    E l'Excel della pratica contiene soltanto la nota verificata
