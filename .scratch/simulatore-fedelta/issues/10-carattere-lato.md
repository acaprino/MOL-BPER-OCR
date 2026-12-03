# 10 — Carattere Lato

**Bloccato da:** 01. Va prima di 04 e 05.

## Cosa consegna

PEF 3.0 e la Scheda Privati del simulatore usano Lato, il carattere del vero applicativo, incluso nel simulatore.

## Criteri di accettazione

- [ ] Lato (licenza OFL) è servito dal simulatore con la sua licenza; nessun carattere scaricato a runtime.
- [ ] Le pagine PEF 3.0 (Home, Ricerca, Elenco, finestre) e la Scheda Privati lo usano; le pagine PEF 2.0 restano in Arial.
- [ ] Larghezze delle colonne, limite del nome tagliato e metriche della verità ritarate e misurate contro i fotogrammi.
- [ ] Il contenitore Modal non ha più bisogno di Selawik; i 2 test falliti per il carattere passano.

## Prove

Il «1» con il piede orizzontale nelle schermate del 27/11/2026; sulle 14 voci del filtro Tipo Lato ha lo scarto medio
più basso (2,2 px contro 2,4 di Segoe UI e 5,8 di Arial).

## Esito

Tentativo del 28/11/2026, **annullato** (patch e misure in `.scratch/simulatore-fedelta/lato-tentativo/`). Con Lato a
12 px per intestazioni e righe, come oggi Segoe UI, tre misure dei fotogrammi vanno in direzioni opposte: le colonne
guidate dall'etichetta escono strette (Importo € 117 contro 122, riquadro del nome tagliato 74 contro 79), quella
guidata dal nome esce larga (Denom. 201 contro 192). Sulle schermate del 27/11 l'altezza delle maiuscole
dell'intestazione è 15 px contro 13 delle cifre delle righe (rapporto 1,15, uguale su tre schermate): il vero elenco ha
due grandezze, il simulatore una sola, tarata su Segoe UI.

Prossimo passo, se si riprende: adattare due grandezze (intestazione e righe) alle tre misure dei fotogrammi, poi
rimisurare `list_font_metrics.json` con il carattere incluso (su Modal: con Segoe UI il contenitore misurerebbe Selawik),
aggiornare verità e istantanea, e giudicare con `measure_fidelity` le viste 1-3 contro le schermate di riferimento.
Home, Ricerca e cornice hanno altre grandezze tarate su Segoe UI.

Ripreso e **fatto** il 28/11/2026 per l'Elenco Pratiche. Griglia su Modal (fit.cjs): intestazioni Lato bold 12,4 px e righe
11,5 px rientrano in tutte le misure dei fotogrammi di bper_list_columns.cjs (le 14 colonne, Denom. 193,5 su 192,
riquadro tagliato 76,2 su 79, bordi di ABI, NDG, Denom. e N°). Il rapporto delle grandezze (1,08) è più basso dell'1,15
letto sull'altezza delle lettere: a 13-15 px un pixel di errore basta a spiegarlo. Metriche rimisurate con --measure;
dodicesima modifica dell'istantanea; nomi di confine dei test e tre nomi di profilo spostati. Browser 256 su 256 (i due
fallimenti del carattere e l'audit della verità ora passano). Home, Ricerca, cornice e Scheda Privati restano in Segoe UI
(Selawik resta nel contenitore): sono tarate con spaziature su Segoe UI, da rifare con le loro misure.

Misure di fedeltà su Modal (fidelity.py nello scratchpad; measure_scheda.py ora accetta CHROME_PATH):
- Elenco, schermate 1-3, differenza sfocata: Segoe UI (Selawik) 1,47 / 1,48 / 1,45; Lato ovunque 1,50 / 1,59 / 1,63 con
  deriva di 1 px a y=390; Lato solo nella tabella 1,51 / 1,60 / 1,64 senza quella deriva. Adottata la tabella sola. Resta
  una deriva di 2 px a y=230 nella vista 3 e una differenza un po' più alta della base Selawik (che non è il Segoe UI di
  Windows su cui era tarata).
- Scheda Privati, cinque schermate: Segoe UI 1,16 / 1,05 / 1,27 / 1,17 / 1,18; Lato (x1, x0,977, x0,95, senza
  spaziature) sempre peggio, 1,22-2,11, e una deriva di 6 px nella schermata 4. Resta in Segoe UI.
- Home e Ricerca: i fotogrammi 01m35s e 01m39s non sono nel repository; restano in Segoe UI. Selawik resta nel contenitore.

Ultimo giro (uno solo, regola fissata prima): griglia con --bl-pad e margine dell'imbuto. Il migliore, 12,75 / 11,4 px,
pad 8,3, margine 7,5, porta il peggior rapporto da 0,96 a 0,64 e il rapporto delle grandezze a 1,12; sulle schermate 1-3
abbassa la differenza (1,42 / 1,53 / 1,57 contro 1,51 / 1,60 / 1,57) ma aggiunge una deriva a y=230 in tutte e tre
(+0,+1; +3,+1; -1,+1) e la vista 3 non torna allineata: **non adottato**. Residui di 12,4 / 11,5: etichette lunghe
senza imbuto strette di 1,5-2,2 px, etichette corte con imbuto larghe di 1,4-1,9 px; NDG a 0,1 px dal margine, riquadro
tagliato a 0,2. Indicano etichette un po' piccole e padding/margini (tarati su Segoe UI) un po' grandi.
Intestazione della tabella BStore a 12,4 px come quella sopra: differenza uguale, nuova deriva a y=454 (-1,-2):
**non adottata**, resta a 11,5 px grassetto.
Esito: il ticket 10 è fatto in parte. Tabella dell'elenco in Lato; Home, Ricerca, Scheda Privati e la pagina intorno alla
tabella no; Selawik serve ancora nel contenitore.
