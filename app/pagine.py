"""Le pagine web del correttore: HTML scritto a mano, letto dalla cartella pagine/."""

from pathlib import Path

from fastapi.responses import HTMLResponse

CARTELLA = Path(__file__).parent / "pagine"
# CSS, JavaScript e icona, serviti così come sono su /statici (vedi app/main.py).
STATICI = Path(__file__).parent / "statici"


def regole_di_sicurezza() -> dict[str, str]:
    """Cosa il browser può fare con la pagina.

    Content-Security-Policy: solo file di questo sito (niente script, stili o
    immagini da altri siti, niente codice scritto dentro l'HTML), la pagina non
    si può mettere dentro un altro sito e non invia moduli altrove.

    "pragma: no mutate" sui nomi: mutmut prova le maiuscole e le minuscole, ma i
    nomi degli header HTTP non le distinguono (come Retry-After in app/main.py):
    mutante equivalente vero. I valori invece sono controllati dai test.
    """
    return {
        "Content-Security-Policy": (  # pragma: no mutate (vedi sopra)
            "default-src 'self'; object-src 'none'; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'"
        ),
        "X-Content-Type-Options": "nosniff",  # pragma: no mutate (vedi sopra)
        "Referrer-Policy": "no-referrer",  # pragma: no mutate (vedi sopra)
    }


def pagina(nome: str) -> HTMLResponse:
    """La pagina così com'è nel file (scritto in UTF-8, come dice la risposta)."""
    return HTMLResponse((CARTELLA / nome).read_bytes(), headers=regole_di_sicurezza())


def pagina_correggi() -> HTMLResponse:
    return pagina("correggi.html")


def pagina_come_funziona() -> HTMLResponse:
    return pagina("come-funziona.html")
