# Quattro prompt già compilati, da incollare a mano in Gemini (Nano Banana)

> **Uso storico del lotto 01.** Il percorso `data/genai-desktop-v1` è stato assorbito in [desktop-multiapp](../../data/desktop-multiapp/README.md). Cercare il lotto nelle informazioni di origine dei record `test_robustezza`. Queste immagini restano escluse dal fit e dalla scelta delle soglie. Conservare il lotto originale senza rigenerarlo.

Uno per modalità. Copia il blocco intero. Per averne altri cambia programma, stato della finestra, tema e contenuto.

## B. Cornice con riquadro magenta (poi si incolla la pagina dell'emulatore)

```text
You produce a photorealistic, pixel-accurate full-screen screenshot of an Italian bank employee's Windows
desktop, exactly as captured by the operating system: no photo of a monitor, no device mockup, no
perspective, no watermark, no caption. All UI text is crisp and legible, in the fonts the named program
really uses. The display runs at 150% Windows scaling; program toolbars together take at most 15% of the
screen height. Operating system and every program are in Italian. Every name, number and amount is
fictional. Keep the strings given in quotes exactly as written. Aspect ratio 16:9, 2K.

### TASK
Generate a Windows desktop screenshot in which the web page area of one program window is a single flat
rectangle filled with pure magenta #FF00FF, with sharp edges and no text, shadow or gradient inside it.

### SCENE
- Operating system: Windows 11 light theme, taskbar at the bottom with 7 icons, default Windows wallpaper.
- Program in the foreground: Firefox, free window covering about 80% of the screen, 6 tabs,
  bookmarks bar visible.
- The active tab title reads "Nuova PEF" and the address bar shows "pef.intranet.local/nuovapef/pratica".
- Other visible elements: a Windows notification in the bottom right corner of the desktop.

### MAGENTA AREA
It covers exactly the page viewport of the Firefox window: below its toolbars, inside the window frame.
Nothing overlaps it.

### OUTPUT
One screenshot, nothing else.
```

## A. Pagina PEF ridisegnata (allega prima uno screenshot dell'emulatore, mai uno reale)

```text
You produce a photorealistic, pixel-accurate full-screen screenshot of an Italian bank employee's Windows
desktop, exactly as captured by the operating system: no photo of a monitor, no device mockup, no
perspective, no watermark, no caption. All UI text is crisp and legible, in the fonts the named program
really uses. The display runs at 150% Windows scaling; program toolbars together take at most 15% of the
screen height. Operating system and every program are in Italian. Every name, number and amount is
fictional. Keep the strings given in quotes exactly as written. Aspect ratio 16:9, 2K.

### TASK
Place the attached web page screenshot inside a realistic Windows desktop, as the page shown in the
foreground program window. Keep the page's layout, colours, table structure, field labels and the
position of every element exactly as in the attachment; only its overall size may change to fit the window.

### SCENE
- Operating system: Windows 10 light theme, taskbar at the bottom with 9 icons, plain dark blue wallpaper.
- Program: Microsoft Edge, maximized, 4 tabs, side panel open on the right.
- Other visible elements: none.

### OUTPUT
One screenshot, nothing else.
```

## C. Terminale AS/400

```text
You produce a photorealistic, pixel-accurate full-screen screenshot of an Italian bank employee's Windows
desktop, exactly as captured by the operating system: no photo of a monitor, no device mockup, no
perspective, no watermark, no caption. All UI text is crisp and legible, in the fonts the named program
really uses. The display runs at 150% Windows scaling; program toolbars together take at most 15% of the
screen height. Operating system and every program are in Italian. Every name, number and amount is
fictional. Keep the strings given in quotes exactly as written. Aspect ratio 16:9, 2K.

### TASK
Generate a Windows desktop screenshot whose foreground window is a 5250 terminal emulator connected to
an IBM i (AS/400) system, showing the screen described below.

### TERMINAL
- Emulator program: IBM i Access Client Solutions, free window covering about 70% of the screen,
  classic black background.
- Screen size: 24 x 80 character grid, monospaced font, every row aligned on the grid.
- Colours: green for normal text, white for headings, blue for column headers, underlined input fields,
  red for error messages.
- Status line at the bottom of the emulator window: "MW   A                                      20/007".

### SCREEN CONTENT (top to bottom)
Row 1: left "FIDI30D", centre "DETTAGLIO POSIZIONE AFFIDAMENTO", right "16/12/26"
Row 2: left "Filiale 00412", right "09:12:44"
Row 4: "NDG . . . . . . . . . . :   00349102    BIANCHI LAURA"
Row 5: "Rapporto  . . . . . . . :   100419284711"
Row 6: "Tipo linea  . . . . . . :   MUTUO IPOTECARIO"
Row 8: "Accordato . . . . . . . :        220.000,00"
Row 9: "Utilizzato  . . . . . . :        215.800,00"
Row 10: "Scadenza  . . . . . . . :   30/09/2032"
Row 11: "Stato . . . . . . . . . :   ATTIVO"
Row 13: "Garanzie collegate  . . :   1   IPOTECA I GRADO"
Row 20: "Premere Invio per continuare."
Row 22: "F3=Fine   F5=Aggiorna   F7=Garanzie   F12=Annullo"
Row 24: in red, "Posizione in revisione: variazioni non consentite."

### DESKTOP
Windows 10 light theme, taskbar at the bottom with 6 icons, plain grey wallpaper.

### OUTPUT
One screenshot, nothing else.
```

## D. Altro programma (distrattore)

```text
You produce a photorealistic, pixel-accurate full-screen screenshot of an Italian bank employee's Windows
desktop, exactly as captured by the operating system: no photo of a monitor, no device mockup, no
perspective, no watermark, no caption. All UI text is crisp and legible, in the fonts the named program
really uses. The display runs at 150% Windows scaling; program toolbars together take at most 15% of the
screen height. Operating system and every program are in Italian. Every name, number and amount is
fictional. Keep the strings given in quotes exactly as written. Aspect ratio 16:9, 2K.

### TASK
Generate a Windows desktop screenshot whose foreground program is Microsoft Word, showing a 3-page
document titled "Relazione istruttoria mutuo" with headings, a table of incomes with five rows that
names a "N. Pratica" and an "NDG", and a signature block. Ribbon tab "Home" selected.

### SCENE
- Operating system: Windows 11 dark theme, taskbar at the bottom with 8 icons.
- Program window state: left half of the screen; File Explorer is visible on the right half.

### OUTPUT
One screenshot, nothing else.
```
