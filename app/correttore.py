import ast

from pydantic import BaseModel


class ErroreSintassi(BaseModel):
    riga: int | None
    colonna: int | None
    messaggio: str
    testo_riga: str | None


def controlla_sintassi(codice: str) -> list[ErroreSintassi]:
    """Legge il codice con ast SENZA eseguirlo e restituisce gli errori di sintassi."""
    try:
        ast.parse(codice)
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
