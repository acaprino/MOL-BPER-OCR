# language: it
Funzionalità: Associazione delle catture alla pratica PEF

  Scenario: Una scheda inattiva non identifica la pratica della nota
    Dato che l'operatore ha acquisito la pratica 10031 con una testata leggibile
    Quando acquisisce una nota della 10042 con la testata illeggibile e legge solo il numero della scheda inattiva 10031
    E torna alla testata leggibile di 10031
    Allora la nota resta fuori dalla riga della pratica 10031 in Dati estratti
