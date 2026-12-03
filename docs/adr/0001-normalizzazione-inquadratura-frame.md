# 0001 — Selezionare e normalizzare la finestra sul monitor acquisito

- **Stato:** Accettato
- **Data della decisione:** 2026-08-17

Il worker acquisisce il monitor e porta i pixel alle coordinate della finestra prima di confrontare frame, riconoscere pagine o estrarre campi. Un solo ritaglio alimenta tutti i consumatori. Se uno di loro parte dal desktop intero, la stessa ROI relativa può cadere sulle schede del browser invece che sulla pagina PEF.

## Come si sceglie la finestra

1. Sul monitor configurato si cerca la finestra applicativa attiva. Il filtro `window_title_contains` è facoltativo: un browser o un client VDI può ospitare PEF senza riportare «BPER» nel titolo. Il PID dell’agent e le superfici della shell Windows sono esclusi.
2. Se il focus è sulla taskbar o sul desktop, il worker verifica la finestra al centro del monitor. Se resta soltanto il desktop, salta il frame e interrompe il contesto pratica.
3. Il rettangolo del sistema operativo può comprendere un’intera sessione remota. L’inquadratura può allora essere affinata dal contenuto. Se la finestra è tagliata o coperta, la guida attende la vista completa prima dell’invio. [Localizzazione e blocco della cattura](0043-stato-pratica-e-blocco-cattura.md)

L’inquadratura stabilisce **quali pixel leggere**. Per decidere se quei pixel appartengano a una vista ammessa, si applicano i controlli dell’[ADR 0042](0042-inquadratura-finestra-attiva-e-guardie-non-bper.md).

## Verifica

I test coprono finestra centrata su sfondo uniforme, scelta del monitor, esclusione delle finestre di sistema e browser senza «BPER» nel titolo. Il comportamento nativo con più monitor e passaggio del focus alla taskbar rimane una verifica da effettuare sulla postazione. [Geometria](../../tests/test_frame_normalize.py) · [Cattura](../../tests/test_bper_capture_framing.py)
