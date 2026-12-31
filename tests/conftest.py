import os
import socket
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
import uvicorn
from playwright.sync_api import Browser, ConsoleMessage, Page, sync_playwright

from app.main import app, limite
from app.pagine import STATICI


@pytest.fixture(autouse=True)
def limite_pulito() -> Iterator[None]:
    """Ogni test parte con il conteggio delle richieste a zero."""
    limite.azzera()
    yield
    limite.azzera()


# --- Per i test nel browser vero (test_browser.py, test_bottoni.py) ---


class CoperturaJS:
    """Quali caratteri dei file JavaScript della pagina sono stati eseguiti.

    Chromium dà, per ogni funzione, dei pezzi (inizio, fine, quante volte): un
    pezzo dentro un altro vale più di quello fuori (es. un if dentro una
    funzione). Un carattere è coperto se almeno un test lo ha eseguito.
    """

    FILE = ("pagina.js", "tema.js")

    def __init__(self) -> None:
        self.eseguiti: dict[str, set[int]] = {nome: set() for nome in self.FILE}
        self.visti: dict[str, set[int]] = {nome: set() for nome in self.FILE}

    def segna(self, script: dict[str, Any]) -> None:
        nome = str(script["url"]).rsplit("/", 1)[-1]
        if not str(script["url"]).endswith("/statici/" + nome) or nome not in self.FILE:
            return
        volte: dict[int, int] = {}
        for funzione in script["functions"]:
            for pezzo in funzione["ranges"]:
                for i in range(pezzo["startOffset"], pezzo["endOffset"]):
                    volte[i] = pezzo["count"]
        self.visti[nome] |= set(volte)
        self.eseguiti[nome] |= {i for i, n in volte.items() if n > 0}

    def righe_mai_eseguite(self) -> dict[str, list[int]]:
        mancano: dict[str, list[int]] = {}
        for nome in self.FILE:
            testo = (STATICI / nome).read_text(encoding="utf-8")
            fuori = [
                i
                for i in range(len(testo))
                if (i not in self.eseguiti[nome]) and not testo[i].isspace()
            ]
            righe = sorted({testo.count("\n", 0, i) + 1 for i in fuori})
            if righe:
                mancano[nome] = righe
        return mancano


copertura = CoperturaJS()


FILE_NEL_BROWSER = {"test_browser.py", "test_bottoni.py"}
stato = {"raccolti": set(), "tolti": False}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    stato["raccolti"] = {i.path.name for i in items} & FILE_NEL_BROWSER


def pytest_deselected(items: list[pytest.Item]) -> None:
    if any(i.path.name in FILE_NEL_BROWSER for i in items):
        stato["tolti"] = True


def pytest_sessionfinish(session: pytest.Session) -> None:
    # Il controllo ha senso solo quando girano TUTTI i test nel browser (come
    # nella CI): con un test solo, quasi tutto il file risulta non eseguito.
    # Con Stryker il file è cambiato apposta (i mutanti): lì conta solo se i
    # test falliscono, non la copertura (stryker.pagina.config.json).
    if stato["raccolti"] != FILE_NEL_BROWSER or stato["tolti"]:
        return
    if os.environ.get("COPERTURA_JS") == "no":
        return
    mancano = copertura.righe_mai_eseguite()
    if mancano:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
        print(
            f"\nJavaScript della pagina mai eseguito dai test (file: righe): {mancano}"
        )


def porta_libera() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta: int = s.getsockname()[1]
        return porta


@pytest.fixture(scope="module")
def indirizzo() -> Iterator[str]:
    porta = porta_libera()
    server = uvicorn.Server(uvicorn.Config(app, port=porta, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    # Si aspetta che il server sia pronto, al massimo 30 secondi: largo, così
    # anche un computer lento ci sta.
    for _ in range(3000):
        if server.started:
            break
        time.sleep(0.01)  # pausa per non occupare la CPU, non una misura
    assert server.started
    yield f"http://127.0.0.1:{porta}"
    server.should_exit = True
    thread.join()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    # Nella CI il Chromium di Playwright; altrove si può usare Chrome già
    # installato con CANALE_BROWSER=chrome. Si chiude alla fine di questo file:
    # Playwright tiene aperto un suo ciclo asyncio, che disturberebbe i test
    # dopo (asyncio.run non parte se un ciclo è già aperto).
    with sync_playwright() as p:
        aperto = p.chromium.launch(channel=os.environ.get("CANALE_BROWSER"))
        yield aperto
        aperto.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    contesto = browser.new_context()
    # Stryker (mutanti del JavaScript) dice quale mutante accendere con una
    # variabile d'ambiente, che il browser non vede: gliela passiamo noi.
    mutante = os.environ.get("__STRYKER_ACTIVE_MUTANT__")
    if mutante is not None:
        contesto.add_init_script(
            f"globalThis.__stryker__ = {{activeMutant: {mutante!r}}}"
        )
    pagina = contesto.new_page()
    # Copertura del JavaScript della pagina, misurata da Chromium stesso: per
    # ogni pezzo di codice, quante volte è stato eseguito.
    cdp = contesto.new_cdp_session(pagina)
    cdp.send("Profiler.enable")
    cdp.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
    yield pagina
    for script in cdp.send("Profiler.takePreciseCoverage")["result"]:
        copertura.segna(script)
    contesto.close()


@pytest.fixture
def problemi(page: Page) -> list[str]:
    """Errori della console del browser (es. una regola di sicurezza violata)."""
    trovati: list[str] = []

    def guarda(messaggio: ConsoleMessage) -> None:
        if messaggio.type == "error":
            trovati.append(messaggio.text)

    page.on("console", guarda)
    page.on("pageerror", lambda errore: trovati.append(str(errore)))
    return trovati
