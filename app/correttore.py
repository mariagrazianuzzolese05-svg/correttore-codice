import warnings

from pydantic import BaseModel

NOME_FILE = "<codice>"

# compile() avvisa con SyntaxWarning per alcune cose che funzionano ancora ma sono
# sbagliate (es. "\d" in una stringa, `x is 1`). Gli avvisi del codice dell'utente
# li ignoriamo: gli stessi casi li segnala Ruff come consigli in italiano (W605,
# F632). Il filtro si imposta una volta sola qui, non dentro la funzione, perché
# cambiare i filtri mentre più richieste girano insieme nei thread non è sicuro.
warnings.filterwarnings("ignore", category=SyntaxWarning, module=NOME_FILE)


class ErroreSintassi(BaseModel):
    riga: int | None
    colonna: int | None
    messaggio: str
    testo_riga: str | None


def controlla_sintassi(codice: str) -> list[ErroreSintassi]:
    """Controlla la sintassi come fa Python prima di eseguire, SENZA eseguire.

    compile() trova anche gli errori che ast.parse non vede (es. `return` fuori
    da una funzione, `break` fuori da un ciclo): crea il bytecode e basta.
    """
    try:
        compile(codice, NOME_FILE, "exec")
    except SyntaxError as errore:
        testo = (errore.text or "").rstrip("\n") or None
        return [
            ErroreSintassi(
                riga=errore.lineno,
                colonna=errore.offset,
                messaggio=errore.msg,
                testo_riga=testo,
            )
        ]
    except (ValueError, RecursionError, MemoryError):
        return [
            ErroreSintassi(
                riga=None,
                colonna=None,
                messaggio="Codice troppo complesso o non leggibile",
                testo_riga=None,
            )
        ]
    return []
