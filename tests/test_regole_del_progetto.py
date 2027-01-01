"""Regole del progetto controllate in automatico, leggendo il codice con ast.

mutmut salta le funzioni con decoratore (@app.get, @app.post): copiarle per
mutarle registrerebbe la rotta due volte. Quindi una rotta può contenere solo
`return` di una chiamata a una funzione normale (che mutmut muta) oppure di un
valore fisso (controllato dai test). Se qualcuno ci mette della logica, questo
test diventa rosso.
"""

import ast
import re
from pathlib import Path

CARTELLA_APP = Path(__file__).parent.parent / "app"


def funzioni_con_decoratore() -> list[
    tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]
]:
    trovate = []
    for file in sorted(CARTELLA_APP.glob("*.py")):
        albero = ast.parse(file.read_text(encoding="utf-8"))
        for nodo in ast.walk(albero):
            if (
                isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef)
                and nodo.decorator_list
            ):
                trovate.append((f"{file.name}:{nodo.name}", nodo))
    return trovate


def e_un_nome(nodo: ast.expr) -> bool:
    return isinstance(nodo, ast.Name | ast.Attribute)


def e_solo_un_return_semplice(funzione: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    if len(funzione.body) != 1 or not isinstance(funzione.body[0], ast.Return):
        return False
    valore = funzione.body[0].value
    if isinstance(valore, ast.Await):
        valore = valore.value
    if isinstance(valore, ast.Call):
        argomenti = valore.args + [k.value for k in valore.keywords]
        return e_un_nome(valore.func) and all(e_un_nome(a) for a in argomenti)
    try:
        ast.literal_eval(valore)  # type: ignore[arg-type]
    except ValueError:
        return False
    return True


def test_le_rotte_ci_sono() -> None:
    nomi = [nome for nome, _ in funzioni_con_decoratore()]
    assert nomi == [
        "main.py:health",
        "main.py:home",
        "main.py:come_funziona",
        "main.py:correggi",
    ]


def test_le_rotte_contengono_solo_un_return_semplice() -> None:
    con_logica = [
        nome
        for nome, funzione in funzioni_con_decoratore()
        if not e_solo_un_return_semplice(funzione)
    ]
    assert con_logica == []


def test_il_controllo_riconosce_la_logica_dentro_una_rotta() -> None:
    codice = """
@app.post("/x")
def rotta(r):
    if r.a:
        return 1
    return 2

@app.post("/y")
def calcolo(r):
    return r.a + 1

@app.post("/z")
def chiamata_con_calcolo(r):
    return f(r.a + 1)

@app.post("/k")
def calcolo_in_un_argomento_con_nome(r):
    return f(a=r.a + 1)

@app.post("/l")
def funzione_scritta_dentro_la_rotta(r):
    return (lambda: r.a + 1)()

@app.post("/ok1")
def chiamata_semplice(r):
    return f(r.a, b=r.b)

@app.post("/ok2")
async def chiamata_semplice_con_await(r):
    return await f(r)
"""
    funzioni = [
        n
        for n in ast.walk(ast.parse(codice))
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    risultati = [e_solo_un_return_semplice(f) for f in funzioni]
    assert risultati == [False, False, False, False, False, True, True]


# Questi test non servono a uccidere mutanti: test_schema prova lo schema
# dell'API dall'esterno, questo file controlla le regole del progetto,
# test_browser e test_bottoni provano CSS, sicurezza e bottoni in un browser
# vero (lenti, e i mutanti Python li uccidono gli altri test; i mutanti del
# JavaScript della pagina li cerca Stryker, stryker.pagina.config.json);
# test_container prova l'immagine Docker, non il codice Python (e mutmut non
# ricostruisce l'immagine per ogni mutante).
FUORI_DA_MUTMUT = {
    "test_schema.py",
    "test_regole_del_progetto.py",
    "test_browser.py",
    "test_bottoni.py",
    "test_container.py",
}


def test_mutmut_usa_tutti_i_file_di_test() -> None:
    # Un file di test dimenticato in setup.cfg lascia vivi mutanti che i suoi
    # test ucciderebbero (successo nella PR 3, trovato in revisione).
    cartella = Path(__file__).parent
    configurazione = (cartella.parent / "setup.cfg").read_text(encoding="utf-8")
    elencati = set(re.findall(r"tests/(test_\w+\.py)", configurazione))
    tutti = {file.name for file in cartella.glob("test_*.py")}
    assert elencati == tutti - FUORI_DA_MUTMUT
