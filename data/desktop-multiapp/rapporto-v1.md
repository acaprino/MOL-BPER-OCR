# Lotto 01 — completo, 100 schermate accettate su 100

16 dicembre 2026 · [Indice delle immagini](indice.html) · [Manifest delle 100 accettate](manifest.jsonl)

**Risoluzione inferiore a 2K.** La prova iniziale ha restituito 1344 × 756 px.
Nessuna immagine raggiunge 2000 px sul lato lungo. Per tutte le accettate vale la
variante del lancio con scala 100%, larghezza minima del riquadro di 600 px e
dimensioni native. Mancano 21:9 e 5:4. Lo scarto massimo rispetto al rapporto
nominale è 0,053%.

| Rapporto | Dimensioni native e quantità | Totale |
|---|---|---:|
| 16:9 | 46 da 1344 × 756 e 14 da 1672 × 941 | 60 |
| 3:2 | 12 da 1248 × 832 e 8 da 1536 × 1024 | 20 |
| 4:3 | 13 da 1152 × 864 e 7 da 1448 × 1086 | 20 |

## Bilancio delle generazioni

| Modalità | Accettate | Scartate | Restituite |
|---|---:|---:|---:|
| B · Cornice e PEF nativa | 40 | 42 | 82 |
| A · PEF ridisegnata | 6 | 0 | 6 |
| C · Terminale 5250 | 24 | 1 | 25 |
| D · Altri programmi | 30 | 2 | 32 |
| **Totale** | **100** | **45** | **145** |

Il primo controllo su 12 scene aveva dato 3 su 3 per modalità. Il primo giro con
Gemini si è fermato per quota HTTP 429 dopo 97 immagini, con 90 accettate in via
provvisoria. Di queste, 71 restano nel lotto. Delle 48 immagini restituite dalla
generazione nativa di Codex, 29 sono entrate nel lotto. Lo strumento non espone
l'identificativo esatto del modello sottostante. Il seme identifica la variante
richiesta e non garantisce di riprodurre gli stessi pixel.

**Almeno 146 richieste su un limite di 170.** Il conteggio comprende 145 risposte
con immagine e almeno un HTTP 429. Il numero storico di richieste senza immagine
non è disponibile. Non è possibile certificare il totale esatto. I tentativi
aggiuntivi autorizzati hanno mantenuto il requisito del componente unico.
La 091 è passata al quinto tentativo, la 077 al settimo.

| Motivo principale di scarto | Numero |
|---|---:|
| Componenti magenta multipli | 19 |
| Finestra massimizzata che lascia scoperta l'area di lavoro | 12 |
| PWA con barra degli indirizzi | 5 |
| Riquadro pieno al 98% o meno | 3 |
| Bordo senza campione pulito | 3 |
| Prova di ingresso sotto 2K | 1 |
| Magenta fuori dal bordo | 1 |
| Doppione della 078 a distanza pHash 2 | 1 |

Scarti per contenitore, inclusa la prova di ingresso, in ordine di frequenza
assoluta: Citrix 11, PWA 9, Edge 8, modalità IE 6, RDP 5, Firefox 2, Chrome 2,
ACS 1 e Outlook 1. Il registro locale completo associa un motivo principale a ogni scarto. I conteggi comprendono
i tentativi ripetuti sulla stessa scena.

## Ripresa e confronto visivo

- Le immagini da 091 a 100 completano, nell'ordine, le posizioni 13, 64, 67, 81–84 e 94–96 del piano.
- Sostituite le cinque PWA con URL (015, 018, 022, 028, 037) e le cinque finestre
  segnalate come massimizzate (003, 068, 076, 077, 079).
- Il controllo esteso ha richiesto altre nove sostituzioni. In 023 e 025 mancava
  un campione pulito per il bordo inferiore. In 006, 020, 027, 060, 078, 081 e 082
  rimaneva visibile il desktop. Gli originali scartati restano nella cartella locale di generazione.
- Verificati visivamente i tratti distintivi del contenitore e i margini delle
  finestre nelle 100 accettate, rispetto alle etichette del piano. Le PWA hanno
  il titolo senza URL. La verifica visiva dell'agente non sostituisce una
  revisione umana. L'indice rimanda ai PNG nativi.
- Su 4.950 coppie la distanza pHash minima è 8 (022/037 e 043/050). Nessuna
  coppia supera la soglia di somiglianza che impone lo scarto (distanza ≤ 4).

## Incolla e tooltip

Tutte le 40 cornici B hanno un solo componente magenta a ±10 per canale, pieno
dal 98,21% al 100%. I riquadri misurano 948–1672 px di larghezza e 471–976 px di
altezza. Le 40 catture da pratiche sintetiche distinte coincidono pixel per pixel
con la pagina nell'immagine finale. Nessuna pagina ridimensionata o estesa fuori
dal riquadro. Il margine bianco interno di 39 px dove presente appartiene alla
pagina originale. Le correzioni esterne sono confinate ai 6 px adiacenti.

Nessun pixel finale entro ±60 da #FF00FF. Nella fascia esterna non restano
pixel con min(R,B) − G ≥ 45 e |R − B| < 60. Prima della pulizia si rilevava
un filetto rosa in tutte le 39 cornici del primo giro. Riutilizzate 23 cornici.

Il titolo di Gestione Fidi da solo non distingue le viste. Portando `#pd-tip`
in vista prima della cattura e confrontando posizione DOM e bordi nel PNG
si passa da 4 a 16 tooltip interi su 16 (5 s6, 5 s7, 6 s8). Le viste s1, s4,
s5 e s9 hanno 6 immagini ciascuna. Le fasi provengono dal navigatore
dell'emulatore, con 28 istruttorie, 6 verifiche preliminari e 6 valori nulli.

## Altri controlli e limiti

L'OCR offline riconosce le etichette fisse nelle 40 B e nelle 6 A. In A il testo
resta inaffidabile e la fase è nulla. Nelle 24 C sono registrati il titolo,
almeno due tasti funzione e nessun marcatore PEF. I quattro errori hanno testo
rosso nella parte bassa. Le sei pagine hanno quattro esempi ciascuna, 18 a
24 × 80 e 6 a 27 × 132. L'allineamento esatto delle celle non è misurato.
L'applicativo AS/400 reale del processo resta da identificare.

In D si contano 5 esempi per ciascuno di Word, Excel, Outlook, PDF e siti
esterni, 3 di Esplora file e 2 desktop vuoti. Titolo OCR presente nelle 28
finestre, controllo visivo per i due desktop. Per le immagini invariate di
A, C e D sono stati riusati gli esiti OCR registrati. I testi minuti generati
possono differire, per esempio nelle intestazioni di Excel in 094 e nel dominio
di posta in 060.

## Uso nel ciclo di training

Il [set di verifica](README.md) conserva i 100 PNG finali. Le 145 generazioni
e i 45 scarti sono documentati nel registro locale originale del lotto.
Il manifest pubblicato aggiunge le impronte delle immagini e dei prompt, la
provenienza e il ruolo verificato nel corpus nativo. Per 29 immagini lo strumento
non ha esposto l'ID del modello. Il campo resta nullo.

Alla tolleranza ±35 il rettangolo del componente corrisponde al riquadro usato
in soli 2 casi su 40. Si conserva l'incolla nativa verificata a ±10.
La [decisione 0069](../../docs/adr/0069-test-robustezza-desktop.md) circoscrive
il lotto alla verifica della robustezza di DINOv3. Le 46 pratiche PEF provengono
dal gruppo di addestramento. L'esito sulle cornici si riporta a parte dalle
misure su pratiche mai viste.
