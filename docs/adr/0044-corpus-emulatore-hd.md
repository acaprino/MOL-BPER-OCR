# 0044 — Screenshot HD nativi dell'emulatore per i dataset dei modelli

- **Stato:** Accettato. La dimensione unica del corpus è superata dall'[ADR 0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md); il corpus separato `genai` per applicativi e distrattori è regolato dall'[ADR 0068](0068-corpus-genai-multi-applicativo.md).
- **Data della decisione:** 2026-12-03

## Contesto

Il router deve distinguere varianti della stessa pagina che cambiano in pochi pixel, come i tooltip di Fidi e Garanzie. L'emulatore permette di catturare queste varianti alla risoluzione di esercizio, riprodurre lo stesso stato e ottenere le etichette dal DOM. Le registrazioni documentano l'aspetto e le interazioni da riprodurre nell'emulatore.

## Decisione

Addestramento, calibrazione, validazione e test di DINO, OCRia-nano e LiLT usano solo PNG nativi generati dall'emulatore. Il corpus versionato usa **1912 × 1012** per PEF e **1920 × 945** per Scheda Privati. Il manifest dichiara la provenienza e la geometria. Le catture vengono assegnate per pratica e verificate per evitare che un'immagine identica attraversi gli split.

Le soglie DINO vengono scelte sul gruppo di controllo. LiLT usa un bundle separato per il test del candidato congelato. I ritagli per OCRia-nano derivano dalle stesse catture e ne ereditano il ruolo. La risoluzione 224 o 448 px si applica al tensore di ingresso DINO dopo aver letto il PNG nativo. [Comandi e manifest](../../src/training/README.md)

## Verifica

La prima versione, `emulator-hd-v1`, contiene 2.050 screenshot di 150 pratiche sintetiche. Il router è stato misurato su 134 viste del processo, incluse 44 con tooltip, e 15 schermate **Note a Istruttoria** fuori processo.

| Router | Viste corrette | Tooltip corretti | Fuori processo accettate |
|---|---:|---:|---:|
| DINOv2 distribuito | 41/134 | 0/44 | 7/15 |
| DINOv3 prototipi, 224 px | 114/134 | 37/44 | 0/15 |
| DINOv3 testa lineare, 224 px | 131/134 | 43/44 | 0/15 |
| DINOv3 prototipi, 448 px | 121/134 | 35/44 | 0/15 |
| DINOv3 testa lineare, 448 px | 131/134 | 41/44 | 0/15 |

Il confronto misura il routing a partire dal viewport dell'emulatore. La misura del rifiuto copre il distrattore Note a Istruttoria. [Esecuzione Modal](https://modal.com/apps/alfio-caprino/main/ap-8nhArdqRycnoaRJ6A401MZ)

I test verificano il rifiuto di geometrie e provenienze estranee al corpus, lo split per pratica e il conteggio degli errori. [Test del corpus](../../tests/test_emulator_hd_corpus.py) · [Test del benchmark](../../tests/test_dino_router_benchmark.py)
