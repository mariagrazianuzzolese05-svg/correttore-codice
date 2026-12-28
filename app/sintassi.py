"""Gli errori di sintassi più comuni, spiegati in italiano.

Per ognuno: il messaggio di Python che lo riconosce, una frase corta, il
"Perché?" e un esempio. Per 9 errori c'è anche una correzione della riga
scritta: si mostra solo se, con la riga corretta, Python legge tutto il codice
senza errori (meglio nessuna correzione che una sbagliata).
Gli altri errori (per esempio gli "invalid syntax" generici, che coprono casi
diversi) restano con il messaggio di Python, senza spiegazione nostra.
"""

import ast
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from app.voci import Correzione, Esempio


@dataclass(frozen=True)
class Spiegazione:
    messaggio_python: (
        str  # espressione regolare: deve combaciare con tutto il messaggio
    )
    messaggio: str
    perche: str
    esempio: tuple[str, str]


SPIEGAZIONI: dict[str, Spiegazione] = {
    "due punti": Spiegazione(
        r"expected ':'",
        "Mancano i due punti `:` alla fine di questa riga.",
        "Le righe che aprono un blocco (`def`, `if`, `elif`, `else`, `for`, `while`, `try`, `except`, `class`) finiscono sempre con `:`. I due punti dicono a Python: adesso arrivano le righe spostate a destra che fanno parte di questo blocco.",
        ("def somma(a, b)", "def somma(a, b):"),
    ),
    "print": Spiegazione(
        r"Missing parentheses in call to 'print'\. Did you mean print\(\.\.\.\)\?",
        "`print` vuole le parentesi: `print(...)`.",
        "In Python 3 `print` è una funzione, e le funzioni si chiamano con le parentesi, come `len(x)`. `print` senza parentesi era del Python 2, che non si usa più.",
        ("print 'ciao'", "print('ciao')"),
    ),
    "uguale": Spiegazione(
        r"invalid syntax\. Maybe you meant '==' or ':=' instead of '='\?",
        "Per confrontare due valori si usa `==`, non `=`.",
        "`=` mette un valore in una variabile (`x = 1`). `==` chiede se due valori sono uguali (`x == 1`). Dentro un `if` o un `while` fai una domanda, quindi serve `==`.",
        ("if voto = 10:", "if voto == 10:"),
    ),
    "parentesi aperta": Spiegazione(
        r"'[(\[{]' was never closed",
        "Questa parentesi si apre ma non si chiude mai.",
        "Ogni `(`, `[` o `{` deve avere la sua chiusura. Finché non la trova, Python pensa che la riga continui sotto, e l'errore può sembrare più in basso di dove è davvero. Conta le parentesi aperte e quelle chiuse sulla riga.",
        ("totale = (prezzo + iva", "totale = (prezzo + iva)"),
    ),
    "parentesi chiusa": Spiegazione(
        r"unmatched '[)\]}]'",
        "Questa parentesi chiude qualcosa che non è mai stato aperto.",
        "Python legge da sinistra a destra e abbina ogni chiusura all'ultima parentesi aperta. Qui trova una `)`, `]` o `}` senza nessuna aperta prima: c'è una chiusa di troppo, oppure manca un'apertura più a sinistra.",
        ("x = (1 + 2))", "x = (1 + 2)"),
    ),
    "virgolette": Spiegazione(
        r"unterminated (f-)?string literal \(detected at line \d+\)",
        "Il testo tra virgolette non si chiude su questa riga.",
        "Una stringa inizia e finisce con lo stesso tipo di virgolette (`'...'` oppure `\"...\"`) sulla stessa riga. Se manca quella finale, Python prende tutto il resto della riga come testo e non trova la fine.",
        ("nome = 'Anna", "nome = 'Anna'"),
    ),
    "virgolette triple": Spiegazione(
        r"unterminated triple-quoted string literal \(detected at line \d+\)",
        'Le virgolette triple `"""` si aprono ma non si chiudono mai.',
        "Con tre virgolette il testo può andare su più righe, quindi Python cerca la chiusura fino alla fine del file. Se non la trova, tutto il codice sotto diventa testo.",
        ('"""Calcola il totale.', '"""Calcola il totale."""'),
    ),
    "virgola": Spiegazione(
        r"invalid syntax\. Perhaps you forgot a comma\?",
        "Tra questi valori manca probabilmente una virgola.",
        "In una lista, in una tupla o tra gli argomenti di una funzione i valori si separano con `,`. Due valori uno accanto all'altro, senza niente in mezzo, per Python non hanno senso.",
        ("voti = [7 8 9]", "voti = [7, 8, 9]"),
    ),
    "blocco vuoto": Spiegazione(
        r"expected an indented block after .* on line \d+",
        "Dopo i `:` della riga sopra serve almeno una riga spostata a destra.",
        "Il blocco di un `def`, `if`, `for`… è fatto dalle righe spostate a destra (di solito 4 spazi) sotto la riga con i `:`. Se la riga dopo non è spostata, il blocco è vuoto e Python non lo accetta. Se non sai ancora cosa scrivere, metti `pass`.",
        ("if x > 0:\nprint(x)", "if x > 0:\n    print(x)"),
    ),
    "rientro inatteso": Spiegazione(
        r"unexpected indent",
        "Questa riga è spostata a destra senza motivo.",
        "In Python gli spazi all'inizio della riga hanno un significato: si va più a destra solo dopo una riga che finisce con `:`. Una riga normale deve stare allineata a quella sopra.",
        ("x = 1\n    y = 2", "x = 1\ny = 2"),
    ),
    "rientro a metà": Spiegazione(
        r"unindent does not match any outer indentation level",
        "Questa riga torna indietro, ma non si allinea a nessuna riga sopra.",
        "Quando un blocco finisce, la riga dopo deve tornare esattamente allo stesso punto di una riga più in alto (per esempio 0 o 4 spazi). Qui gli spazi sono una via di mezzo, e Python non sa a quale blocco appartiene.",
        ("if x:\n        a = 1\n    b = 2", "if x:\n    a = 1\nb = 2"),
    ),
    "tab e spazi": Spiegazione(
        r"inconsistent use of tabs and spaces in indentation",
        "In questo rientro ci sono tab e spazi mescolati.",
        "Un tab e quattro spazi sullo schermo sembrano uguali, ma per Python sono cose diverse, e non può sapere quanto vale un tab. Usa solo spazi: quattro per ogni livello.",
        ("\ta = 1  # con un tab", "    a = 1  # con 4 spazi"),
    ),
    "return fuori": Spiegazione(
        r"'return' outside function",
        "`return` si può usare solo dentro una funzione.",
        "`return` vuol dire: esci dalla funzione e dai questo valore a chi l'ha chiamata. Fuori da una funzione non c'è nessuno a cui darlo. Spesso la riga non è spostata abbastanza a destra per stare dentro il `def`.",
        (
            "def doppio(x):\n    y = x * 2\nreturn y",
            "def doppio(x):\n    y = x * 2\n    return y",
        ),
    ),
    "break fuori": Spiegazione(
        r"'(break|continue)' (outside loop|not properly in loop)",
        "`break` e `continue` si possono usare solo dentro un ciclo `for` o `while`.",
        "`break` esce dal ciclo e `continue` passa al giro dopo: senza un ciclo intorno non hanno niente da fermare o da saltare. Spesso la riga non è spostata abbastanza a destra per stare dentro il ciclo.",
        (
            "while True:\n    riga = input()\nbreak",
            "while True:\n    riga = input()\n    break",
        ),
    ),
    "elif dopo else": Spiegazione(
        r"'elif' block follows an 'else' block",
        "`elif` deve venire prima di `else`.",
        "Python prova le condizioni in ordine: `if`, poi ogni `elif`, e `else` per ultimo, per tutti gli altri casi. Dopo l'`else` non restano casi, quindi lì un `elif` non ha senso.",
        (
            "if x > 0:\n    ...\nelse:\n    ...\nelif x == 0:\n    ...",
            "if x > 0:\n    ...\nelif x == 0:\n    ...\nelse:\n    ...",
        ),
    ),
    "assegnare a una chiamata": Spiegazione(
        r"cannot assign to function call.*",
        "A sinistra dell'`=` ci va un nome, non una chiamata di funzione.",
        "`=` mette il valore di destra nel nome di sinistra. `f()` non è un nome ma il risultato di una chiamata, e lì dentro non si può mettere niente. Forse volevi confrontare con `==`, oppure salvare il risultato in una variabile.",
        ("calcola() = 10", "risultato = calcola()"),
    ),
}

# Oltre a SyntaxError, compile() può dare questi errori con codice molto strano
# (MemoryError: 20.000 segni meno di fila). ValueError e RecursionError con
# Python 3.14 non li abbiamo visti, ma la documentazione li prevede: restano per
# sicurezza, in un posto solo per tutti i controlli.
NON_SI_COMPILA = (ValueError, RecursionError, MemoryError)
NOME_FILE = "<codice>"
CHIUSURA = {"(": ")", "[": "]", "{": "}"}
STAMPA = re.compile(r"(\s*)print\s+(.+?)\s*")
RIGA_DEL_BLOCCO = re.compile(r"on line (\d+)")
# Le correzioni ricevono: tutte le righe, la riga e la colonna dell'errore (da 1),
# il messaggio di Python. Restituiscono la riga corretta, o None se non sanno.
Correttore = Callable[[list[str], int, int, str], str | None]


def rientro(riga: str) -> str:
    """Gli spazi e i tab all'inizio della riga."""
    return riga[: len(riga) - len(riga.lstrip())]


def chiudi_a_fine_riga(testo: str, chiusura: str) -> str | None:
    """Aggiunge la chiusura in fondo, prima dei `:` finali se ci sono."""
    if "#" in testo:
        return None  # con un commento non si sa dove finisce il codice
    corpo = testo.rstrip()
    if corpo.endswith(":"):
        return corpo[:-1] + chiusura + ":"
    return corpo + chiusura


def metti_i_due_punti(righe: list[str], riga: int, colonna: int, _: str) -> str:
    testo = righe[riga - 1]
    # I due punti subito dopo l'ultima parola, prima degli spazi e del commento.
    fine = len(testo[: colonna - 1].rstrip())
    return testo[:fine] + ":" + testo[fine:]


def metti_le_parentesi_a_print(
    righe: list[str], riga: int, _: int, __: str
) -> str | None:
    testo = righe[riga - 1]
    trovato = STAMPA.fullmatch(testo)
    if trovato is None or "#" in testo:
        return None
    return f"{trovato[1]}print({trovato[2]})"


def metti_doppio_uguale(
    righe: list[str], riga: int, colonna: int, _: str
) -> str | None:
    testo = righe[riga - 1]
    uguale = testo.find("=", colonna - 1)
    if uguale < 0:
        return None
    return testo[:uguale] + "==" + testo[uguale + 1 :]


def chiudi_la_parentesi(
    righe: list[str], riga: int, colonna: int, _: str
) -> str | None:
    testo = righe[riga - 1]
    chiusura = CHIUSURA.get(testo[colonna - 1 : colonna])
    if chiusura is None:
        return None
    return chiudi_a_fine_riga(testo, chiusura)


def togli_la_parentesi(righe: list[str], riga: int, colonna: int, _: str) -> str:
    testo = righe[riga - 1]
    return testo[: colonna - 1] + testo[colonna:]


def chiudi_le_virgolette(
    righe: list[str], riga: int, colonna: int, _: str
) -> str | None:
    testo = righe[riga - 1]
    virgolette = next((c for c in testo[colonna - 1 :] if c in "'\""), None)
    if virgolette is None:
        return None
    return chiudi_a_fine_riga(testo, virgolette)


def sposta_nel_blocco(
    righe: list[str], riga: int, _: int, messaggio: str
) -> str | None:
    trovato = RIGA_DEL_BLOCCO.search(messaggio)
    if trovato is None:
        return None
    riga_con_i_due_punti = int(trovato[1])
    if riga_con_i_due_punti == riga:
        return None  # il blocco manca alla fine del file: non c'è una riga da spostare
    testo = righe[riga - 1]
    return rientro(righe[riga_con_i_due_punti - 1]) + "    " + testo.lstrip()


def allinea_alla_riga_sopra(righe: list[str], riga: int, _: int, __: str) -> str:
    testo = righe[riga - 1]
    sopra = [
        r for r in righe[: riga - 1] if r.strip() and not r.lstrip().startswith("#")
    ]
    return (rientro(sopra[-1]) if sopra else "") + testo.lstrip()


def tab_in_spazi(righe: list[str], riga: int, _: int, __: str) -> str:
    testo = righe[riga - 1]
    return rientro(testo).replace("\t", "    ") + testo.lstrip()


CORREZIONI: dict[str, Correttore] = {
    "due punti": metti_i_due_punti,
    "print": metti_le_parentesi_a_print,
    "uguale": metti_doppio_uguale,
    "parentesi aperta": chiudi_la_parentesi,
    "parentesi chiusa": togli_la_parentesi,
    "virgolette": chiudi_le_virgolette,
    "blocco vuoto": sposta_nel_blocco,
    "rientro inatteso": allinea_alla_riga_sopra,
    "tab e spazi": tab_in_spazi,
}


def quale_errore(messaggio_python: str) -> str | None:
    """Il nome dell'errore nella tabella, se il messaggio di Python è noto."""
    for nome, spiegazione in SPIEGAZIONI.items():
        if re.fullmatch(spiegazione.messaggio_python, messaggio_python):
            return nome
    return None


# Ruff segna con questa riga un errore che trova solo a fine codice (es. una
# parentesi mai chiusa: "unexpected EOF"), mentre Python lo segna sulla riga
# della parentesi aperta.
FINE_DEL_CODICE = 0
MAI_CHIUSA = re.compile(r"'[(\[{]' was never closed")


def e_un_errore_vero(
    codice: str, errore: SyntaxError, righe_ruff: frozenset[int]
) -> bool:
    """Un errore trovato dopo aver cambiato il codice: è vero o è una conseguenza?

    È vero se anche Ruff vede un errore su quella riga (o, per una parentesi mai
    chiusa, a fine codice), oppure se il codice si legge (ast.parse) e l'errore
    arriva dopo, da compile() (es. `return` fuori da una funzione): cambiare una
    riga non può crearne uno così.
    """
    if errore.lineno in righe_ruff:
        return True
    if FINE_DEL_CODICE in righe_ruff and MAI_CHIUSA.fullmatch(errore.msg):
        return True
    try:
        ast.parse(codice)
    except (SyntaxError, *NON_SI_COMPILA):
        return False
    return True


def correzione_sicura(
    righe: list[str], riga: int, nuova: str | None, righe_ruff: frozenset[int]
) -> Correzione | None:
    """La correzione, solo se con la riga nuova Python legge il codice.

    Se più avanti c'è un altro errore, la correzione va bene lo stesso quando
    quell'errore è vero (vedi e_un_errore_vero) e non nasce dalla riga nuova.
    """
    if nuova is None:
        return None
    codice = "\n".join([*righe[: riga - 1], nuova, *righe[riga:]])
    try:
        compile(codice, NOME_FILE, "exec")
    except SyntaxError as errore:
        # compile() dà sempre la riga dell'errore: cast serve solo a mypy.
        dopo = cast(int, errore.lineno)  # pragma: no mutate
        if dopo <= riga or not e_un_errore_vero(codice, errore, righe_ruff):
            return None
    except NON_SI_COMPILA:
        return None
    return Correzione(da_riga=riga, a_riga=riga, prima=righe[riga - 1], dopo=nuova)


def esempio(nome: str) -> Esempio:
    prima, dopo = SPIEGAZIONI[nome].esempio
    return Esempio(prima=prima, dopo=dopo)
