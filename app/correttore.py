import warnings

from app.voci import Voce

NOME_FILE = "<codice>"
LINK = "https://docs.python.org/3/library/exceptions.html#SyntaxError"
NON_SI_LEGGE = (
    "Python non riesce a leggere il codice a questa riga, quindi il programma "
    "non parte: il messaggio di Python dice cosa si aspettava."
)
TROPPO_COMPLESSO = "Codice troppo complesso o non leggibile"

# compile() avvisa con SyntaxWarning per alcune cose che funzionano ancora ma sono
# sbagliate (es. "\d" in una stringa, `x is 1`). Qui gli avvisi si ignorano: li
# raccoglie app/avvisi.py in un processo a parte. Il filtro si imposta una volta
# sola qui, non dentro la funzione, perché cambiare i filtri mentre più richieste
# girano insieme nei thread non è sicuro.
warnings.filterwarnings("ignore", category=SyntaxWarning, module=NOME_FILE)


def controlla_sintassi(codice: str) -> list[Voce]:
    """Controlla la sintassi come fa Python prima di eseguire, SENZA eseguire.

    compile() trova anche gli errori che ast.parse non vede (es. `return` fuori
    da una funzione, `break` fuori da un ciclo): crea il bytecode e basta.
    """
    try:
        compile(codice, NOME_FILE, "exec")
    except SyntaxError as errore:
        return [
            Voce(
                riga=errore.lineno,
                colonna=errore.offset,
                tipo="errore",
                regola="sintassi",
                messaggio=NON_SI_LEGGE,
                messaggio_python=errore.msg,
                perche=None,
                testo_riga=(errore.text or "").rstrip("\n"),
                correzione=None,
                esempio=None,
                link=LINK,
            )
        ]
    except (ValueError, RecursionError, MemoryError):
        return [
            Voce(
                riga=None,
                colonna=None,
                tipo="errore",
                regola="sintassi",
                messaggio=TROPPO_COMPLESSO,
                messaggio_python=None,
                perche=None,
                testo_riga="",
                correzione=None,
                esempio=None,
                link=LINK,
            )
        ]
    return []
