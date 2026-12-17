# Questioni aperte

## Operatore e navigazione

| Questione | Perché serve una conferma |
|---|---|
| Come si comporta la cattura su monitor piccoli, VDI e finestre affiancate? | Le prove di [riconoscimento](riconoscimento-schermo-intero.md) sul simulatore hanno evidenziato scambi tra dettagli e falsi blocchi. Serve una prova indipendente in postazione. |
| Quando una pratica può avanzare o dirsi conclusa? | Il numero PEF già separa fascicoli dello stesso NDG. Restano da validare con MOL stati, permessi, obbligatorietà e [regole simulate di chiusura](processo-operativo-data-entry.md#verifica-delle-fonti-e-punti-aperti). |

Il percorso osservato, le varianti opzionali e l’esito di ogni acquisizione sono descritti nella [guida al data entry](guida-pef.md) e nella [navigazione dell’edge-agent](navigazione-edge.md).

## Modelli e accuratezza

- Confermare con l’operatore le diciture dei tooltip e i sinonimi di Tipo da aggiungere, in particolare quando un’abbreviazione consente di ricostruire un valore.
- Il client usa già OCRia-nano e LiLT. Concordare soglie per campo e fascia di risoluzione e misurare qualità e latenza dell’intera catena su frame reali autorizzati. [Stato dei modelli](ocr-lilt.md)
- Concordare la soglia di accettazione del provider VLM su più pratiche. La baseline storica del settembre 2026 è riferita a una sola pratica e a un determinato modello. [Come confrontare le estrazioni](07-getting-started.md)
- Verificare i modelli del catalogo con le revisioni effettive degli SDK e mantenere il listino dei costi. Una voce senza prezzo produce una stima nulla.
- Misurare quanto il pretrattamento dell’edge-agent cambia la lettura rispetto al percorso da file. [Architettura](04-architecture.md)

## Sviluppo e distribuzione

- Restano da definire ambienti dell’operatore supportati, aggiornamento delle installazioni portable, approvazione delle release, visibilità dei risultati dei test e responsabilità sul contratto esterno dei campi.
- Valutare il futuro della cattura generica, del formato dei risultati in errore e del dispatch degli aggiornamenti Tkinter al thread UI.
- L’incidente di luglio 2026 ha comportato la riscrittura della cronologia. Restano da confermare revoca della vecchia chiave e aggiornamento dei cloni precedenti. Le credenziali servono ai provider VLM da file e vanno escluse dal pacchetto desktop. [Chiavi API e cronologia Git](../README.md#chiavi-api-e-cronologia-git)

Le decisioni già prese su dataset, merge, pagine sorgenti, routing e packaging si consultano nell’[indice degli ADR](adr/README.md).
