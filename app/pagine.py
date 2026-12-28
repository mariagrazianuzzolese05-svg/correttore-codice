"""Le pagine web del correttore: HTML scritto a mano, letto dalla cartella pagine/."""

from pathlib import Path

from fastapi.responses import HTMLResponse

CARTELLA = Path(__file__).parent / "pagine"


def pagina(nome: str) -> HTMLResponse:
    """La pagina così com'è nel file (scritto in UTF-8, come dice la risposta)."""
    return HTMLResponse((CARTELLA / nome).read_bytes())


def pagina_correggi() -> HTMLResponse:
    return pagina("correggi.html")


def pagina_come_funziona() -> HTMLResponse:
    return pagina("come-funziona.html")
