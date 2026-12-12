# 03 — Nota secondo il canale

**Bloccato da:** 02

## Cosa consegna

La nota della richiesta di una pratica Bstore ha il modello completo; quella di una pratica standard o da mediatore è testo libero.

## Criteri di accettazione

- [x] Una pratica BMB ha in nota: Numero Finanziamento FICS, Numero proposta DESK, Codice immobile, Valore immobile presunto, IMPORTO INSERIMENTO PRE-VENDITA, IMPORTO PER PRIMA CASA, IMPORTO RICHIESTO, poi il testo libero.
- [x] Una pratica BMS o BMM non ha nessuna riga del modello.
- [x] La verità del simulatore riporta la nota mostrata.
- [x] Un test per canale lo afferma sui dati e uno sulla pagina.

## Esito

Fatto il 28/11/2026. Seme versione 10: `bstore_template()` scrive le dieci righe reali (FICS, DESK, perizia, valore,
uso abitativo, dettaglio, PRE-VENDITA, PRIMA o SECONDA CASA, RICHIESTO, codice immobile) solo per le pratiche con
evidenza che inizia per B. I due insiemi di profili riscritti allo stesso modo (gen-01: 26 con modello, 6 senza;
gen-02: 24 con modello, 9 dei quali con valori inventati, 5 senza). Sette note di gen-02 accorciate a mano e dieci
unite in un paragrafo: il modello più lungo le aveva spinte oltre la finestra della vista 9 o fuori dai quartili reali.
Il controllo delle fughe ignora le finestre di 40 caratteri fatte solo di parole del modello e di importi.
