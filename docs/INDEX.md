# Documentazione MutuiOnline BPER

[Decisioni architetturali](adr/README.md) · Percorso di lettura, stato delle proposte, limiti di distribuzione e corrispondenza degli identificativi.

## Operazioni e modelli

| Obiettivo | Documento |
|---|---|
| Validare il data entry con MOL e seguire i punti aperti | [Evidenze e questionario operativo (Word modificabile)](Mutui-BPER-evidenze-e-questionario-MOL.docx) · Schermate simulate, dodici anomalie, 269 campi e verbale di collaudo |
| Lavorare una pratica, controllare le fonti e gestire le anomalie | [Guida operativa](processo-operativo-data-entry.md) · [Registro filtrabile](../data/processo-mutui/registro.html) · [366 esercizi e varianti](../bper-emulator/README.md#catalogo-dei-366-esercizi) |
| Confrontare schermate, tempi e chiusura del data entry | [Chiusura](processo-operativo-data-entry.md#ripetere-la-chiusura) · [Riscontri per funzione](processo-operativo-data-entry.md#confronto-con-le-registrazioni) · [Confronto locale](processo-operativo-data-entry.md#rigenerare-e-navigare-il-confronto-locale) |
| Seguire un mutuo tra applicativi, regole, campi e riprodurre le varianti | [Specifica unificata processo mutui (12 video + 12 esempi)](processo-mutui.md) · [Atlante navigabile](../data/processo-mutui/indice.html) · [Registro video](../data/recordings-index/README.md) · [Simulatore](../bper-emulator/README.md) |
| Scegliere i dati di addestramento o di verifica | [Indice dei dati](../data/README.md) · [Dataset desktop-multiapp per DINOv3](../data/desktop-multiapp/README.md) |
| Usare l'Edge Agent, la GUI Tkinter e la CLI con quickstart, screenshot, tutorial ed esempi | [Manuale utente](manuale-utente.md) · [Pratica sbagliata e ripresa](manuale-utente.md#47-blocco-di-sicurezza-cattura-in-pausa) |
| Verificare la prima linea proposta e la garanzia associata | [Esempio con F2 sopra F1](manuale-utente.md#due-fidi-nella-stessa-pratica) · [Numero illeggibile o garanzia da verificare](manuale-utente.md#numero-illeggibile-o-garanzia-da-verificare) |
| Sbloccare «Nota · verifica cifre e segni» prima di esportare | [Esempi e nuova acquisizione](manuale-utente.md#doppia-lettura-della-nota) · [Doppia lettura OCR e limiti](adr/0064-doppia-lettura-nota.md) |
| Capire PEF 3.0 e PEF 2.0, i tipi di pratica e le varianti, e raccogliere i 45 campi | [Guida a PEF: realtà di interesse e uso](guida-pef.md) · [Confronto con la registrazione del 26/11/2026](registrazione-pef-2026-11-26.md) |
| Orientarsi nella pratica e capire come il programma sceglie il prossimo passo | [Mappa dell’operatore](navigazione-edge.md#mappa-per-chi-lavora-in-pef) · [Grafo operativo](navigazione-edge.md#grafo-operativo-per-il-programma) · [Corrispondenza tra viste e tappe](navigazione-edge.md#dalla-singola-vista-alla-tappa) |
| Riprendere una sessione, una bozza o una copia di sicurezza | [Recupero dopo un arresto](recupero-sessioni.md) |
| Aggiornare e confrontare i due percorsi OCR con LiLT | [Modelli e ciclo di aggiornamento](ocr-lilt.md) · [Comandi](../src/training/README.md) |
| Valutare LiLT per la beta PEF su finestre diverse | [Pagine native e filtri del client](../data/pef-beta/lilt-layout-v2/README.md) · [Candidato P2 e limiti della validazione](../models/pef-beta/lilt-layout-v2/README.md) |
| Preparare training, validazione e test | [Corpus nativo](adr/0044-corpus-emulatore-hd.md) · [Misure del router](../models/README.md#confronti-storici-dei-router) · [Risoluzioni e finestre](adr/0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) |
| Generare schermate sintetiche multi-applicativo (cornici, AS/400, distrattori) | [Cattura nativa](../data/desktop-multiapp/README.md#riproduzione) · [Contratto](adr/0077-desktop-multiapp.md) |
| Consultare i prompt storici del lotto 01 riservato alla robustezza | [Lancio](schermate-sintetiche/lancio-lotto-01.md) · [Vincoli ed esiti](schermate-sintetiche/prompt-nano-banana.md) · [Prompt singoli](schermate-sintetiche/prompt-singoli.md) |
| Capire lo scatto automatico | [Guida tecnica](riconoscimento-schermo-intero.md) · [Testa e osservazione](adr/0071-la-testa-decide-lo-scatto.md) · [Bordi e visibilità](adr/0001-normalizzazione-inquadratura-frame.md) · [Viste dal testo](adr/0050-vista-gestione-fidi-letta-dal-testo.md) |
| Verificare il riconoscimento PEF per dimensione e disposizione delle finestre | [Priorità dei layout P0, P1 e P2](riconoscimento-schermo-intero.md#riconoscimento-dei-layout-pef) · [Collaudo della beta MOL](playbook-edge-agent.md#controlli-ripetibili-per-la-beta-pef) |
| Addestrare e verificare DINOv3 su Modal | [Prompt per il router e il riconoscimento a schermo intero](avvio-dinov3-desktop.md) |
| Aggiungere una vista, uno step o un applicativo al flusso | [Procedura](../src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo) · [Catalogo dei processi](../processes/README.md) |
| Provare la navigazione senza aprire l’applicativo bancario | [Simulatore](../bper-emulator/README.md) · [Cattura e replay](../bper-emulator/live_test_README.md) · [Piano delle prove dinamiche](piano-prove-dinamiche-simulatore.md) |

## Applicazione e sviluppo

| Argomento | Documenti |
|---|---|
| Scopo, utenti, funzioni | [Sintesi](00-executive-summary.md) · [Panoramica](01-overview.md) · [Funzionalità](02-features.md) |
| Installazione e configurazione | [Avvio](07-getting-started.md) · [Configurazione e problemi frequenti](10-configuration-guide.md) |
| Struttura del codice | [Architettura](04-architecture.md) · [Mappa](mappa-codice.md) · [Directory e moduli](09-project-anatomy.md) · [Tecnologie](03-tech-stack.md) |
| Campi e interfacce | [Modello dati](06-data-model.md) · [API Python](12-python-api.md) · [Glossario](11-glossary.md) |
| Flussi tecnici di estrazione | [Workflow](05-workflows.md) · [Riferimento in inglese](how-it-works.md) |
| Registrare una criticità e prevenirne la ricomparsa | [Registro problemi Edge Agent](problemi-edge-agent.md) · [Modello per un nuovo caso](problemi-edge-agent.md#come-aggiornare-il-registro) |
| Verificare le correzioni prima del rilascio | [Playbook Edge Agent](playbook-edge-agent.md#collaudo-del-pacchetto-windows) · [Piano per cattura, OCR e integrità delle pratiche](piano-correzioni-ocr.md) |
| Decisioni e storia | [ADR](adr/README.md) · [Domande aperte](08-open-questions.md) · [Piano storico degli esperimenti](next-ver-plan.md) |
