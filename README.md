# Tactics-Lab - Serie A Volleyball Edition

Applicazione desktop Python per gestire giocatori e squadre di pallavolo,
visualizzarne la disposizione sul campo e salvare/recuperare le rotazioni.

## Requisiti

- Python 3
- Tkinter
- SQLite 3 (incluso nella libreria standard Python)

Non sono richiesti pacchetti Python di terze parti.

## Avvio su GNU/Linux

Su Ubuntu/Debian, se Tkinter non è già installato:

```bash
sudo apt update
sudo apt install python3 python3-tk
```

Aprire un terminale nella cartella estratta e avviare:

```bash
python3 app.py
```

In alternativa:

```bash
bash run_linux.sh
```

È necessaria una sessione grafica desktop attiva per visualizzare la GUI.

## Avvio su Windows

Con Python 3 installato, eseguire `run_windows.bat` oppure:

```powershell
python app.py
```

## Database e dati

Il database SQLite `tactics_lab.db` si trova accanto al programma. Al primo
avvio vengono create le tabelle e, se necessario, inseriti i giocatori demo.
Le modifiche effettuate nell'applicazione vengono salvate in questo file.

Per ripartire da un database vuoto, chiudere il programma e spostare o
rinominare `tactics_lab.db`; al successivo avvio il programma ricreerà il
database e caricherà i dati demo.

## Funzioni principali

- CRUD di giocatori e squadre.
- Associazione e trasferimento dei giocatori tra squadre.
- Filtro della rosa per ruolo e squadra.
- Inserimento/rimozione di singoli giocatori dal campo senza cancellarli dal
  database.
- Inserimento in campo di tutti i giocatori della squadra filtrata tramite il
  pulsante sopra il campo.
- Trascinamento delle pedine, salvataggio/caricamento/eliminazione degli Step
  e animazione dallo Step 1 allo Step 2.

## File

- `app.py`: applicazione.
- `tactics_lab.db`: dati SQLite persistenti.
- `Documentazione_Tecnica_Tactics_Lab.pdf`: relazione tecnica e guida utente.
- `Guida_Studio_Codice_Tactics_Lab.pdf`: guida tecnica per preparare
  l'esposizione del codice.
- `run_linux.sh`: avvio e controllo del supporto Tkinter su Linux.
- `run_windows.bat`: avvio su Windows.
