import json
import re
import subprocess
import sys
from typing import Any, Literal

from app.correzioni import (
    A_CAPO,
    DIPENDONO_DAI_NOMI,
    correzione_di_ruff,
    inizi_delle_righe,
    senza_a_capo_finale,
)
from app.sintassi import FINE_DEL_CODICE
from app.spiegazioni import ESEMPI, PERCHE
from app.voci import Esempio, Voce

Livello = Literal["principiante", "intermedio", "avanzato"]
TipoRegola = Literal["si rompe", "stile"]

LIVELLI: list[Livello] = ["principiante", "intermedio", "avanzato"]
TEMPO_MASSIMO = 5
# Ruff scrive tra apici inversi il nome di cui parla: "`os` imported but unused".
NOME_NEL_MESSAGGIO = re.compile(r"`([^`]+)`")

# Per ogni regola di Ruff: da quale livello si mostra e di che tipo è.
# "si rompe" = il programma non fa quello che pensi (crash o risultato sbagliato).
REGOLE: dict[str, tuple[Livello, TipoRegola]] = {
    "F401": ("principiante", "stile"),
    "F841": ("principiante", "stile"),
    "E711": ("principiante", "stile"),
    "E712": ("principiante", "stile"),
    "E722": ("principiante", "stile"),
    "E741": ("principiante", "stile"),
    "F811": ("principiante", "si rompe"),
    "B006": ("principiante", "si rompe"),
    "N805": ("principiante", "si rompe"),
    "F821": ("principiante", "si rompe"),
    "W605": ("principiante", "si rompe"),
    "F632": ("principiante", "si rompe"),
    "F631": ("principiante", "si rompe"),
    "B012": ("principiante", "si rompe"),
    "RUF016": ("principiante", "si rompe"),
    "B007": ("intermedio", "stile"),
    "SIM118": ("intermedio", "stile"),
    "SIM102": ("intermedio", "stile"),
    "RET505": ("intermedio", "stile"),
    "C416": ("intermedio", "stile"),
    "N802": ("intermedio", "stile"),
    "N806": ("intermedio", "stile"),
    "SIM110": ("avanzato", "stile"),
    "SIM108": ("avanzato", "stile"),
    "UP032": ("avanzato", "stile"),
    "PLR2004": ("avanzato", "stile"),
    "BLE001": ("avanzato", "stile"),
    "B904": ("avanzato", "stile"),
    "C901": ("avanzato", "stile"),
}

# Le frasi per chi impara, divise per lingua: per l'inglese basterà aggiungere "en".
FRASI: dict[str, dict[str, str]] = {
    "it": {
        "F401": "Importi qualcosa che non usi: puoi togliere questa riga, il codice resta più pulito.",
        "F841": "Crei questa variabile ma non la usi mai: se il valore non ti serve, non salvarlo.",
        "E711": "Per controllare se una cosa è None si scrive `is None`: `==` può essere cambiato dagli oggetti, `is` no.",
        "E712": "Non serve confrontare con True o False: scrivi `if x:` oppure `if not x:`.",
        "E722": "Un `except` senza tipo cattura tutto, anche Ctrl+C, e nasconde gli errori veri: scrivi quale errore ti aspetti.",
        "E741": "Questo nome si confonde con un numero o con un'altra lettera (l, O, I): usa un nome che dice cosa contiene.",
        "F811": "Questo nome era già definito più sopra e la prima versione si perde: viene usata solo l'ultima.",
        "B006": "Una lista o un dict come valore di default viene creato una volta sola e condiviso tra tutte le chiamate: usa None e crealo dentro la funzione.",
        "N805": "In un metodo di una classe il primo parametro deve essere `self`: senza, la chiamata `oggetto.metodo(...)` dà errore.",
        "F821": "Questo nome non esiste qui: se è un dato dell'oggetto serve `self.` davanti, altrimenti controlla come l'hai scritto.",
        "W605": 'In una stringa questa barra rovesciata non forma un carattere speciale valido: oggi Python la lascia passare con un avviso, in futuro darà errore. Scrivi due barre (`\\\\d`) oppure una stringa grezza (`r"\\d"`).',
        "F632": "`is` controlla se sono lo stesso oggetto, non se hanno lo stesso valore: per confrontare numeri e testi usa `==`.",
        "F631": 'Con le parentesi la condizione diventa una tupla, che è sempre vera: questo `assert` non controlla niente. Scrivilo senza parentesi: `assert condizione, "messaggio"`.',
        "B012": "Un `return`, `break` o `continue` dentro `finally` cancella l'errore che stava uscendo: l'errore sparisce senza che tu lo veda. Mettilo fuori dal `finally`.",
        "RUF016": "Tra le quadre ci sono più valori separati da virgola, ma l'indice di una lista o di una tupla è un numero solo o `inizio:fine`: forse volevi `[0][1]`, oppure manca una virgola prima delle quadre.",
        "B007": "La variabile del `for` non viene usata: se ti serve solo ripetere, chiamala `_`.",
        "SIM118": "Per sapere se una chiave è nel dict basta `chiave in d`: `.keys()` non serve.",
        "SIM102": "Questi due `if` uno dentro l'altro si possono unire con `and`: il codice è più facile da leggere.",
        "RET505": "Dopo un `return` la funzione è già finita: l'`else` non serve, puoi scrivere il codice senza rientro.",
        "C416": "Questa list comprehension copia gli elementi senza cambiarli: basta `list(...)`.",
        "N802": "I nomi delle funzioni in Python si scrivono in minuscolo con il trattino basso (`calcola_totale`).",
        "N806": "Le variabili dentro una funzione si scrivono in minuscolo: le maiuscole si usano per le costanti.",
        "SIM110": "Questo ciclo rifà a mano `any()` o `all()`: con loro il codice è più corto e dice subito cosa controlla.",
        "SIM108": "Questo if/else che assegna un valore si può scrivere su una riga: `x = a if condizione else b`.",
        "UP032": 'Con una f-string (`f"Ciao {nome}"`) il testo è più facile da leggere di `.format()`.',
        "PLR2004": "Questo numero nel codice non dice cosa significa: mettilo in una costante con un nome (`MAX_PRODOTTI = 10`).",
        "BLE001": "`except Exception` cattura quasi tutto e può nascondere errori veri: scrivi gli errori che ti aspetti davvero.",
        "B904": "Dentro un `except`, se lanci un errore nuovo scrivi `raise ... from errore`: così non perdi la causa vera.",
        "C901": "Questa funzione ha troppi rami (if, for, while): dividila in funzioni più piccole, ognuna con un compito.",
    },
}


def regole_del_livello(livello: Livello) -> list[str]:
    fino_a = LIVELLI.index(livello)
    return [
        codice
        for codice, (livello_regola, _) in REGOLE.items()
        if LIVELLI.index(livello_regola) <= fino_a
    ]


def chiedi_a_ruff(codice: str, regole: list[str]) -> list[dict[str, Any]]:
    """Le segnalazioni di Ruff in JSON. Ruff legge il testo: non lo esegue mai."""
    comando = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--isolated",
        "--select",
        ",".join(regole),
        "--output-format",
        "json",
        "-",
    ]
    try:
        risultato = subprocess.run(
            comando,
            input=codice,
            capture_output=True,
            text=True,
            timeout=TEMPO_MASSIMO,
            check=False,  # pragma: no mutate (mutante equivalente: None fa lo stesso)
        )
    except subprocess.TimeoutExpired:
        return []
    # Ruff risponde 1 quando trova qualcosa: 0 = niente da dire, 2 = Ruff si è rotto.
    if risultato.returncode != 1:
        return []
    segnalazioni: list[dict[str, Any]] = json.loads(risultato.stdout)
    return segnalazioni


def righe_sbagliate_per_ruff(codice: str) -> frozenset[int]:
    """Le righe con un errore di sintassi secondo Ruff.

    Python si ferma al primo errore; Ruff li trova tutti, come fa VS Code. Serve
    per capire se un errore trovato dopo è vero o è una conseguenza del primo.
    Un errore che Ruff trova dopo l'ultima riga (es. una parentesi mai chiusa)
    vale FINE_DEL_CODICE.
    """
    ultima = len(A_CAPO.split(senza_a_capo_finale(codice)))
    return frozenset(
        riga if riga <= ultima else FINE_DEL_CODICE
        for s in chiedi_a_ruff(codice, ["F401"])
        if s["code"] == "invalid-syntax"
        for riga in [s["location"]["row"]]
    )


def consigli_di_stile(
    codice: str, livello: Livello = "principiante", lingua: str = "it"
) -> list[Voce]:
    """I consigli di Ruff sul codice (che Python sa già leggere)."""
    segnalazioni = chiedi_a_ruff(codice, regole_del_livello(livello))
    righe = A_CAPO.split(codice)
    inizi = inizi_delle_righe(codice)
    voci = []
    for voce in segnalazioni:
        if voce["code"] not in REGOLE:
            # "invalid-syntax": qui arriva solo codice che Python legge, ma se
            # Ruff la pensasse diversamente gli errori li dice Python.
            continue
        regola = voce["code"]
        riga = voce["location"]["row"]
        correzione = correzione_di_ruff(codice, inizi, voce["fix"])
        prima, dopo = ESEMPI[lingua][regola]
        nuova = Voce(
            riga=riga,
            colonna=voce["location"]["column"],
            tipo=REGOLE[regola][1],
            regola=regola,
            messaggio=FRASI[lingua][regola],
            messaggio_python=None,
            perche=PERCHE[lingua][regola],
            testo_riga=righe[riga - 1],
            correzione=correzione,
            # L'esempio serve solo quando Ruff non sa correggere la riga.
            esempio=None if correzione else Esempio(prima=prima, dopo=dopo),
            link=voce["url"],
        )
        if voce["code"] in DIPENDONO_DAI_NOMI:
            nome = NOME_NEL_MESSAGGIO.search(voce["message"])
            nuova._nome = nome[1] if nome else None
        voci.append(nuova)
    return voci
