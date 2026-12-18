# Decisioni architetturali di MOL-BPER-OCR

**26 decisioni su `develop` · 18 dicembre 2026**

Il riferimento prima del consolidamento è `0097149`. I numeri mancanti restano riservati. [Corrispondenza degli ID](#corrispondenza-degli-id) · [Questioni aperte](#questioni-aperte) · [Guide operative](../INDEX.md)

## Architettura in breve

**Edge Agent.** Il client PyQt6 lavora offline nella sessione Windows. Legge il monitor configurato e, quando disponibile, la finestra attiva. DINOv3 fornisce i token per due risposte. La testa sulle patch propone la pagina e l’area dello scatto automatico. I vicini sul vettore globale alimentano solo il log. Il worker controlla bordi, visibilità, dettaglio, pratica e stabilità. Senza testa valida resta il manuale.

**Lettura e consegna.** Il client registra i pixel e il contesto prima di accodare una lettura al processo locale. PP-OCRv6 trova le righe, OCRia-nano le legge, LiLT e il decoder costruiscono i campi. Il testo distingue le viste. Gli esiti vengono pubblicati in ordine. Il numero PEF collega le sessioni. Verifiche e correzioni precedono l’Excel completo, versionato e attribuito all’operatore.

**Altri percorsi.** CLI e Tkinter elaborano file tramite provider VLM. Condividono schema e normalizzazione con il desktop. Il simulatore ricostruisce un processo più ampio della cattura PEF. I suoi esercizi e il grafo operativo non estendono automaticamente le classi del modello. Il nuovo dataset desktop disciplina i prossimi candidati e lascia invariati i pesi versionati.

## Percorso di lettura

1. Per orientarsi partire da **0041**, poi **0071 → 0001 → 0014 → 0050**. È il percorso per spiegare un mancato scatto o una vista diversa da quella attesa.
2. Per seguire una pratica leggere **0043 → 0046 → 0039 → 0056 → 0058 → 0057**. Per una Nota bloccata partire da **0064**.
3. Per cambiare un modello scegliere prima la popolazione in **0027, 0044, 0049, 0077**. Per il lettore proseguire con **0022 e 0028**. Per i file VLM seguire **0016 → 0004 → 0054**.
4. Per riprodurre un mutuo leggere **0073 → 0075** e confrontare con la [guida al data entry](../processo-operativo-data-entry.md).

## Indice tematico

Lo stato formale si riferisce alla decisione originaria. Le estensioni proposte restano tali anche quando sono presenti nel codice. La colonna di destra descrive i sorgenti di `develop`. La presenza in uno ZIP consegnato richiede un riscontro separato.

### Desktop e cattura

| ADR | Stato formale | Implementazione e confine |
|---|---|---|
| [0041 · Confini offline e pacchetto Windows](0041-edge-agent-solo-offline.md) | Accettata | DINOv3 unico modello visivo del router. Lettura locale, preflight e ricetta PyInstaller. |
| [0040 · Sessione operatore, tray e resilienza](0040-daemon-system-tray-e-notifiche.md) | Accettata | Sessione utente, tema Qt, notifiche e riavvio controllato. |
| [0071 · Classificazione e scatto](0071-la-testa-decide-lo-scatto.md) | Metodo confermato, collaudo bancario aperto | Testa sulle patch ufficiale e primaria. Fra i due metodi del client per lo schermo intero, gli esempi sono secondi per qualità e servono alla diagnosi. |
| [0078 · Verifica della cattura PEF](0078-verifica-cattura-pef.md) | Accettata nei sorgenti | Inquadratura su monitor e finestra, prove appaiate delle teste e lettura delle tabelle. Verifica Windows aperta. |
| [0001 · Inquadratura, visibilità e dettagli](0001-normalizzazione-inquadratura-frame.md) | Accettata con estensione proposta | Monitor o finestra, occlusioni, accordo fra bordi e stima, verifica PEF. |
| [0014 · Visita, stabilità e manuale](0014-acquisizione-per-visita-con-esito.md) | Accettata | Deduplicazione esatta, attesa, esito e retry nel thread proprietario. |
| [0050 · Identità e viste dal testo](0050-vista-gestione-fidi-letta-dal-testo.md) | Fidi accettata, estensioni proposte | Regole Elenco e Fidi, pagina, applicativo e fase già nel lettore. |

### Dal frame al fascicolo

| ADR | Stato formale | Implementazione e confine |
|---|---|---|
| [0043 · Numero PEF, blocchi e copertura](0043-stato-pratica-e-blocco-cattura.md) | Accettata | Contesto per scatto, firma ausiliaria e Mappa. |
| [0079 · Mappa dell’operatore e grafo operativo](0079-mappa-operatore-e-grafo-operativo.md) | Decisione per la beta PEF | Quattro tappe per orientarsi, nove viste nel client e grafo completo per simulatore e registro. |
| [0046 · Processo e ordine dei risultati](0046-processo-locale-di-estrazione.md) | Accettata | Un lavoro offline alla volta, timeout e pubblicazione per sessione. |
| [0022 · OCR e addestramento LiLT](0022-addestramento-lilt-da-revisione-umana.md) | Accettata | OCRia-nano attivo. RapidOCR come detector e percorso storico di confronto. |
| [0028 · Tabelle e colonne](0028-tabelle-elenco-e-soggetti-lette-per-colonna.md) | Accettata | Decoder geometrico, metrica `strict-v6-table-columns`. |
| [0064 · Visibilità e numeri della nota](0064-doppia-lettura-nota.md) | Accettata | Doppia lettura quando esiste l’originale. Conflitto bloccante. |
| [0039 · Recupero locale](0039-recupero-sessioni.md) | Accettata | SQLite cifrato, replica, storico, ripresa dei pendenti. |
| [0056 · Consolidamento e correzioni](0056-export-per-pratica-tra-sessioni.md) | Accettata | Identità di soggetti e fidi, unione fra sessioni. |
| [0058 · Completezza, Coda e tracciato Excel](0058-nessun-export-parziale.md) | Accettata | Nessuna uscita parziale anche in emergenza. |
| [0057 · Operatore e registro delle versioni](0057-versioni-export-acquisizioni-operatore.md) | Accettata | Acquisizioni numerate, decisioni fissate e digest del file. |

### Dati, processo e simulazione

| ADR | Stato formale | Implementazione e confine |
|---|---|---|
| [0027 · Archivio e ruoli delle pratiche](0027-ogni-pratica-ha-un-ruolo.md) | Accettata | CLI e tracciabilità delle valutazioni storiche. |
| [0044 · Corpus nativi dell’emulatore](0044-corpus-emulatore-hd.md) | Accettata | PNG e verità DOM. La singola dimensione resta riferimento. |
| [0049 · Risoluzioni, DPI e zoom](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md) | Requisito accettato | Misure per fascia, copertura ancora parziale. |
| [0077 · Desktop multiapplicativi](0077-desktop-multiapp.md) | Accettata | 4.165 PNG, 3.165 esempi ammessi fra fit, validazione e test. Le 216 aggiunte riguardano solo il fit. |
| [0073 · Grafo e stati del processo mutui](0073-grafo-mutui-e-desktop.md) | Proposta | Proiezioni per catture e simulatore. Regole bancarie da validare. |
| [0075 · Esercizi e chiusura del data entry](0075-catalogo-mutui.md) | Proposta | 366 casi mutui e quattro varianti. I 288 esercizi PEF hanno sessioni e controlli indipendenti. |

### CLI e GUI Tkinter

| ADR | Stato formale | Implementazione e confine |
|---|---|---|
| [0016 · Provider, adapter e prompt](0016-adapter-per-famiglia-di-modelli.md) | Accettata | Ambiente, validazione dei template e famiglie VLM. |
| [0004 · Letture e budget](0004-budget-retry-derivato-dalle-aree.md) | Accettata | Geometria calibrata, anchor, main, retry e provenienza. |
| [0054 · Valutazione di codici ed esiti](0054-valutazione-vlm-identificativi-ed-esiti.md) | Accettata | Identità condivise, esiti misurabili e denominatore. |

## Questioni aperte

| Ambito | Cosa manca |
|---|---|
| [Consegna Windows](../playbook-edge-agent.md#collaudo-del-pacchetto-windows) | Identificare build e asset effettivamente installati. Ripetere sul dispositivo le prove di cattura, tray, blocco e ripresa. I risultati storici su Windows e Linux non attestano la versione installata. |
| [Riconoscimento](../riconoscimento-schermo-intero.md) | Confermare su campioni indipendenti bordi e dettagli, anche con affiancamento, VDI, piccoli monitor e carico. Formalizzare le estensioni al riconoscimento. La fase resta descrittiva. |
| [Modelli e dati](../../models/README.md) | Fissare soglie di estrazione per fascia, misurare nuovi candidati sul dominio finale, verificare collisioni su tutti i volumi e diritti sulle schermate di terzi. |
| [Processo MOL](../processo-operativo-data-entry.md#verifica-delle-fonti-e-punti-aperti) | Convalidare stati distinti, transizioni, permessi, obbligatorietà, 12 anomalie e condizioni di chiusura. I vincoli didattici non provano il comportamento bancario. |
| [Registro e recupero](../recupero-sessioni.md) | Concordare conservazione e informativa. Valutare la protezione dalla perdita delle ultime voci e dal riuso di versioni dopo ripristino. |

## Corrispondenza degli ID

Classificazione dei 65 record presenti in `0097149`, incluso l’ID mantenuto in ogni riga. **A** attuale, **P** parzialmente superato, **S** superato, **R** ridondante, **E** sperimentale, **V** da validare, **N** non architetturale come record autonomo. La classificazione riguarda l’utilità del documento di origine. Gli esiti formali restano distinti.

| Oggi | ID di origine e valutazione | Cosa resta |
|---|---|---|
| 0041 | 0041 P · 0002 S · 0003 S · 0030 S · 0031 S · 0038 S | Confine offline, asset precalcolati e compatibilità di geometria. Ritirato il classificatore a prototipi. |
| 0040 | 0040 A · 0045 A · 0062 N | Sessione utente, avvio Qt e separazione fra configurazione e comandi. |
| 0001 | 0001 P · 0042 P · 0072 V | Inquadratura e controlli, incluse correzioni dei bordi già nel codice. |
| 0014 | 0014 A · 0015 A | Un solo ciclo per manuale ed esiti. |
| 0071 | 0071 V · 0067 E · 0070 P | Voto osservativo, testa attiva, compatibilità. |
| 0050 | 0050 P · 0065 P · 0066 P | Regole testuali dopo la decisione visiva. |
| 0046 | 0046 P · 0013 A | Isolamento, limite effettivo e ordine per job. |
| 0043 | 0043 A · 0048 A · 0051 R | Identità, firma, blocchi e verifica. Per FIFO e timeout vedere anche 0046. |
| 0039 | 0039 A | Recupero e formati estesi. |
| 0056 | 0056 P · 0033 P · 0053 A · 0061 A | Fusione, correzioni e identità del fido. |
| 0057 | 0057 P · 0060 A | Firma e fotografie delle decisioni. |
| 0058 | 0058 A · 0020 A · 0052 P · 0055 S · 0059 A | Verifiche, regole uniche di consegna e colonne. |
| 0064 | 0064 A · 0063 A | Riquadro e concordanza numerica. |
| 0022 | 0022 P · 0034 E · 0036 E | Supervisione LiLT e [alternative rifiutate](../ocr-lilt.md#alternative-al-lettore-locale). |
| 0028 | 0028 A · 0026 P | Decodifica comune, superata la metrica v5. |
| 0027 | 0027 A · 0024 A · 0032 A | Ruoli, eccezione istituzionale e radice dati. |
| 0044 | 0044 P | Origine nativa e split conservati. |
| 0049 | 0049 A | Requisito indipendente dal modello. |
| 0077 | 0077 A · 0068 P · 0069 P | Raccolte riunite con vincoli d’uso preservati. |
| 0073 | 0073 V · 0076 V | Grafo eseguibile e fonti. |
| 0075 | 0075 V · 0074 P | Catalogo e chiusura. Gestione delle finestre in 0073. |
| 0004 | 0004 A · 0010 A · 0018 A · 0019 A | Pipeline VLM, ritagli e fusione. |
| 0016 | 0016 A · 0021 A · 0047 A | Inizializzazione e contratto provider. |
| 0054 | 0054 A · 0017 P | NDG condiviso e codici esatti. |

**Estensione successiva a `0097149`.** La proposta 0078, entrata in `develop` con `8dd05c6` e accorpata a 0075 in `50cf67a`, è in [0075 · Esercizi PEF indipendenti](0075-catalogo-mutui.md#adr-0078). Resta da validare con MOL ed è esterna ai 65 record della tabella.

**Stato originario.** 0034 e 0036 registravano alternative rifiutate. 0051, 0052 e 0061 descrivevano regole senza uno stato formale esplicito. 0065–0067 e 0070–0076 erano proposte. 0077 era indicata come decisione. Gli altri record erano accettati, anche quando il loro contenuto è stato successivamente sostituito.

**ID già ritirati prima di questa revisione.** 0005, 0006, 0008, 0011 e 0012 → 0041. 0007 → 0014. 0009 → 0004. 0023 e 0025 → 0028. 0029 e 0035 → 0027. 0037 → 0043. I testi precedenti restano nella cronologia Git, incluso il riferimento `33c88e6`.
