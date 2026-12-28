"""I testi per chi impara: il "Perché?" di ogni regola e un esempio.

Il "Perché?" lo apre la scheda della pagina: spiega con parole semplici cosa
succede, senza mandare alla documentazione. L'esempio si mostra quando Ruff non
sa correggere la riga scritta (dipende da cosa voleva fare chi scrive).
"""

PERCHE: dict[str, dict[str, str]] = {
    "it": {
        "F811": "Python legge il file dall'alto in basso. Quando trova di nuovo `def f`, la seconda versione prende il posto della prima, che sparisce senza nessun avviso. Se le due funzioni dovevano fare cose diverse, una delle due non viene mai usata.",
        "B006": "Il valore di default viene creato una volta sola, quando Python legge il `def`, non a ogni chiamata. Se la funzione cambia la lista (per esempio con `voti.append(10)`), la modifica resta: la chiamata dopo trova la lista già piena invece che vuota. Con `None` e `if voti is None: voti = []` ogni chiamata parte da una lista nuova.",
        "N805": "Quando scrivi `carrello.add(pasta)`, Python passa da solo `carrello` come primo valore del metodo. Se il primo parametro non è `self`, quel posto lo prende il tuo parametro: `prodotto` diventa il carrello e la pasta non ha più posto, e Python dice che hai passato un valore di troppo.",
        "F821": "Python cerca il nome prima dentro la funzione, poi fuori. Se non lo trova da nessuna parte si ferma con `NameError`. Succede spesso con i dati di un oggetto: dentro un metodo `prodotti` da solo non esiste, esiste `self.prodotti`.",
        "W605": 'In una stringa la barra `\\` serve per i caratteri speciali, come `\\n` (a capo). `\\d` non è uno di questi: oggi Python la tiene così com\'è e scrive un avviso, ma nelle prossime versioni sarà un errore. Con due barre (`\\\\d`) o con `r"..."` dici chiaramente che vuoi proprio la barra.',
        "F632": "`is` non controlla il valore, controlla se è proprio lo stesso oggetto in memoria. Con i numeri piccoli a volte funziona per caso, con altri no: lo stesso codice può dare risultati diversi. `==` controlla il valore, ed è quello che vuoi.",
        "F631": '`assert (x > 0, "messaggio")` crea una tupla di due elementi, e una tupla non vuota è sempre vera. Quindi l\'`assert` passa sempre, anche quando `x` è negativo, e non ti avvisa mai.',
        "B012": "Il blocco `finally` viene eseguito sempre, anche quando c'è un errore. Se dentro c'è un `return` (o `break`, `continue`), la funzione esce normalmente e l'errore viene buttato via: il programma sembra andare bene ma il problema resta nascosto.",
        "RUF016": "`lista[0, 1]` chiede l'elemento alla posizione \"0, 1\", che non esiste: una lista si legge con un numero solo o con `inizio:fine`. Python si ferma con `TypeError`. Spesso manca una virgola tra due liste scritte una dopo l'altra.",
        "F401": "Ogni `import` carica un modulo e chi legge si aspetta di vederlo usato. Se non serve, è una riga che confonde e rallenta un po' l'avvio.",
        "F841": "Una variabile che non usi è spesso il segno di un errore: magari volevi usarla più sotto e hai scritto un altro nome. Se non ti serve davvero, toglierla rende il codice più chiaro.",
        "E711": "`==` chiede all'oggetto se è uguale, e ogni oggetto può rispondere a modo suo. `is` controlla se è proprio lo stesso oggetto. `None` esiste una volta sola in tutto il programma, quindi `is None` è la domanda giusta e non sbaglia mai.",
        "E712": '`if x:` controlla già se `x` è vero. Scrivere `== True` aggiunge un confronto che non serve, e con valori come `1` o `"ciao"` può dare un risultato diverso da quello che pensi.',
        "E722": "`except:` da solo prende ogni errore, anche quelli che non c'entrano: un nome scritto male (`NameError`) o Ctrl+C per fermare il programma. Il programma va avanti come se niente fosse e non scopri dov'è il problema. Se scrivi l'errore che ti aspetti, gli altri restano visibili.",
        "E741": "In molti caratteri `l` (elle) sembra `1` (uno) e `O` sembra `0` (zero). Chi legge il codice può sbagliarsi, e anche tu tra qualche giorno.",
        "B007": 'Se il ciclo non usa la variabile, chiamarla `_` dice a chi legge "qui mi serve solo ripetere". Con un nome vero, chi legge cerca dove viene usata e non la trova.',
        "SIM118": "`chiave in d` cerca già tra le chiavi del dict. `.keys()` aggiunge un passaggio che non serve e rende la riga più lunga.",
        "SIM102": "Se dentro il primo `if` c'è solo il secondo, le due condizioni devono essere vere insieme: `and` lo dice in una riga, con un livello di rientro in meno.",
        "RET505": "Quando la funzione arriva a un `return`, esce subito. Il codice dopo l'`if` viene eseguito solo se la condizione era falsa, quindi l'`else` non serve e il codice resta meno rientrato.",
        "C416": "`[x for x in lista]` prende ogni elemento e lo rimette uguale: è una copia. `list(lista)` fa la stessa cosa e dice subito che è una copia.",
        "N802": "In Python le funzioni si scrivono in minuscolo con il trattino basso, le maiuscole si usano per le classi. Se segui questa regola, chi legge capisce subito cos'è una cosa dal nome.",
        "N806": "Le maiuscole in Python indicano una costante, un valore che non cambia mai. Una variabile dentro una funzione cambia, quindi va in minuscolo.",
        "SIM110": 'Un `for` che restituisce `True` appena trova qualcosa è esattamente quello che fa `any()`. Con `any()` la riga dice subito la domanda: "c\'è almeno uno che…?".',
        "SIM108": "Quando l'`if` e l'`else` fanno solo `x = qualcosa`, la scelta si può scrivere su una riga: `x = a if condizione else b`. Si legge come una frase.",
        "UP032": 'Con la f-string il valore sta dentro il testo, al suo posto: `f"Ciao {nome}"`. Con `.format()` devi contare le graffe e trovare il valore alla fine della riga.',
        "PLR2004": "Tra un mese `if x > 42` non dice perché 42. Con una costante (`MAX_PRODOTTI = 42`) il numero ha un nome, e se cambia lo cambi in un posto solo.",
        "BLE001": "`Exception` comprende quasi tutti gli errori, anche quelli che non ti aspetti e che vorresti vedere. Scrivere gli errori precisi lascia passare quelli veri.",
        "B904": "Quando dentro un `except` lanci un errore nuovo, con `from errore` Python mostra anche la causa vera. Senza, nel messaggio sembra che il primo errore sia successo mentre gestivi l'altro, e capire cosa è andato storto è più difficile.",
        "C901": "Ogni `if`, `for` e `while` apre una strada in più dentro la funzione. Con troppe strade è difficile provarle tutte e capire cosa succede. Dividerla in funzioni piccole, ognuna con un nome, rende ogni pezzo facile da leggere e da provare.",
    },
}

# Per ogni regola: (prima, dopo).
ESEMPI: dict[str, dict[str, tuple[str, str]]] = {
    "it": {
        "F811": (
            "def somma(a, b): ...\ndef somma(a, b, c): ...",
            "def somma_due(a, b): ...\ndef somma_tre(a, b, c): ...",
        ),
        "B006": (
            "def aggiungi(voto, voti=[]):",
            "def aggiungi(voto, voti=None):\n    if voti is None:\n        voti = []",
        ),
        "N805": ("def add(prodotto):", "def add(self, prodotto):"),
        "F821": ("return prodotti", "return self.prodotti"),
        "W605": ('re.compile("\\d+")', 're.compile(r"\\d+")'),
        "F632": ("if x is 1:", "if x == 1:"),
        "F631": ('assert (x > 0, "x negativo")', 'assert x > 0, "x negativo"'),
        "B012": (
            "try:\n    leggi()\nfinally:\n    chiudi()\n    return risultato",
            "try:\n    leggi()\nfinally:\n    chiudi()\nreturn risultato",
        ),
        "RUF016": (
            "voti[0, 1]",
            "voti[0:2]  # i primi due\nvoti[0][1]  # lista dentro lista",
        ),
        "F401": ("import os\nprint('ciao')", "print('ciao')"),
        "F841": ("risultato = calcola()\nreturn 0", "calcola()\nreturn 0"),
        "E711": ("if x == None:", "if x is None:"),
        "E712": ("if pronto == True:", "if pronto:"),
        "E722": ("except:", "except ZeroDivisionError:"),
        "E741": ("l = [3, 5]", "voti = [3, 5]"),
        "B007": (
            "for i in range(3):\n    print('ciao')",
            "for _ in range(3):\n    print('ciao')",
        ),
        "SIM118": ("if chiave in d.keys():", "if chiave in d:"),
        "SIM102": ("if a:\n    if b:\n        print(1)", "if a and b:\n    print(1)"),
        "RET505": (
            "if a:\n    return 1\nelse:\n    return 2",
            "if a:\n    return 1\nreturn 2",
        ),
        "C416": ("copia = [x for x in lista]", "copia = list(lista)"),
        "N802": ("def CalcolaTotale():", "def calcola_totale():"),
        "N806": ("Totale = 0", "totale = 0"),
        "SIM110": (
            "for x in voti:\n    if x > 5:\n        return True\nreturn False",
            "return any(x > 5 for x in voti)",
        ),
        "SIM108": ("if a:\n    b = 1\nelse:\n    b = 2", "b = 1 if a else 2"),
        "UP032": ('"Ciao {}".format(nome)', 'f"Ciao {nome}"'),
        "PLR2004": (
            "if len(carrello) > 42:",
            "MAX_PRODOTTI = 42  # in cima al file\nif len(carrello) > MAX_PRODOTTI:",
        ),
        "BLE001": ("except Exception:", "except (KeyError, ValueError):"),
        "B904": (
            'except KeyError:\n    raise ValueError("manca")',
            'except KeyError as errore:\n    raise ValueError("manca") from errore',
        ),
        "C901": (
            "def fai_tutto():\n    # legge, controlla e stampa",
            "def leggi(): ...\ndef controlla(): ...\ndef stampa(): ...",
        ),
    },
}
