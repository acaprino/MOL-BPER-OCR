# language: it
Funzionalità: Identità delle pratiche nel ripristino e nel replay

  Scenario: Il ripristino conserva la pratica originale di una nota in sospeso
    Dato che l'archivio contiene una nota pendente della pratica 31 e una testata della 42
    Quando si riapre la sessione interrotta
    Allora la nota recuperata appartiene alla pratica 31

  Scenario: Il replay distingue due pratiche con lo stesso NDG
    Dato che il simulatore registra due pratiche con lo stesso NDG
    Quando il replay elabora entrambi gli scatti dopo il cambio di pratica
    Allora il report confronta ogni nota con il numero pratica dello scatto
