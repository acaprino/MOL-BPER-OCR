# 06 — Catalogo applicativi e macchina a stati del flusso

**Stato:** proposta aggiornata (03/12/2026), da confermare

**Bloccato da:** 01, 04

## Cosa consegna

Il lavoro dell'operatore è modellato come **flusso di lavoro dichiarato come dati** (applicativi → step sequenziali `0..N` → viste riconoscibili e dati attesi) governato da una **macchina a stati osservata dallo schermo, non bloccante**:

- **Percorso nominale (`0 → N`):** ogni pratica ha una sequenza ordinata di step (obbligatori e opzionali) che attraversano uno o più applicativi.
- **Navigazione libera:** l'operatore può andare avanti, **tornare indietro** su uno step già completato, **saltare** uno o più step (anche per errore), **interrompere** (`paused`) per fare altro e **riprendere da un punto qualsiasi** del flusso.
- **Stato sempre leggibile:** per ogni pratica la macchina a stati sa sempre applicativo attivo, step corrente, step completati, step **saltati** (`skipped`, lasciati indietro rispetto al punto raggiunto), step residui, stato del flusso (`active` / `paused` / `completed`) e prossimo step consigliato.
- **Estensibilità come dati:** oggi il catalogo contiene un solo applicativo reale (`BPER PEF` con i suoi step e campi); un secondo applicativo o step si aggiunge nei dati senza cambiare il motore.

## Criteri di accettazione

- [ ] Esiste un descrittore dati del flusso (applicativi, step ordinati `0..N`, viste e campi attesi, obbligatorio/opzionale) e una macchina a stati pura e testata separatamente dalla UI.
- [ ] Con il catalogo attuale (solo PEF BPER) il comportamento esistente dell'agent e tutti i test su Modal restano invariati e verdi.
- [ ] I test verificano tutte le transizioni non lineari sulla stessa pratica: avanzamento `0 → N`, salto in avanti con segnalazione degli step saltati, ritorno indietro senza perdere il già fatto, pausa in qualsiasi punto, ripresa da uno step arbitrario (anche diverso da quello lasciato) e completamento finale.
- [ ] Un test aggiunge un secondo applicativo finto nel flusso (solo dati + riferimenti) e verifica il passaggio tra applicativo 1 e applicativo 2 senza toccare il motore.
- [ ] Nessun applicativo reale oltre a PEF è descritto nei dati di produzione.
