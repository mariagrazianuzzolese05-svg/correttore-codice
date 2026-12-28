"""La pagina in un browser vero (Chromium, con Playwright): CSS e regole di sicurezza.

Il server parte in un thread su una porta libera; il browser apre la pagina come
farebbe una persona. Questi test non uccidono mutanti Python (vedi
test_regole_del_progetto.py): controllano quello che solo un browser vede.
"""

import os
import socket
import threading
import time
from collections.abc import Iterator

import pytest
import uvicorn
from playwright.sync_api import Browser, ConsoleMessage, Page, expect, sync_playwright

from app.main import app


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
    yield contesto.new_page()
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


def colore(page: Page, selettore: str, proprieta: str) -> str:
    valore: str = page.locator(selettore).first.evaluate(
        f"e => getComputedStyle(e).getPropertyValue('{proprieta}')"
    )
    return valore


@pytest.mark.parametrize("percorso", ["/", "/come-funziona"])
def test_la_pagina_si_apre_senza_errori(
    page: Page, indirizzo: str, problemi: list[str], percorso: str
) -> None:
    risposte: list[int] = []
    page.on("response", lambda r: risposte.append(r.status))
    page.goto(indirizzo + percorso)
    expect(page.locator("h1")).to_be_visible()
    assert problemi == []
    # Pagina, stile e icona: tutto trovato.
    assert risposte and all(stato == 200 for stato in risposte)


def test_i_colori_del_tema_chiaro(page: Page, indirizzo: str) -> None:
    page.emulate_media(color_scheme="light")
    page.goto(indirizzo)
    assert colore(page, "body", "background-color") == "rgb(247, 246, 242)"
    assert colore(page, "#correggi", "background-color") == "rgb(15, 118, 110)"


def test_i_colori_del_tema_scuro_del_sistema(page: Page, indirizzo: str) -> None:
    page.emulate_media(color_scheme="dark")
    page.goto(indirizzo)
    assert colore(page, "body", "background-color") == "rgb(22, 23, 26)"


def test_il_tema_scelto_vince_su_quello_del_sistema(page: Page, indirizzo: str) -> None:
    page.emulate_media(color_scheme="dark")
    page.goto(indirizzo)
    page.evaluate("document.documentElement.dataset.tema = 'chiaro'")
    assert colore(page, "body", "background-color") == "rgb(247, 246, 242)"
    page.emulate_media(color_scheme="light")
    page.evaluate("document.documentElement.dataset.tema = 'scuro'")
    assert colore(page, "body", "background-color") == "rgb(22, 23, 26)"


def test_gli_elementi_nascosti_restano_nascosti(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    for id_ in ["codice-letto", "modifica", "esito", "fatto"]:
        expect(page.locator(f"#{id_}")).to_be_hidden()
    expect(page.locator("#codice")).to_be_visible()


def test_codice_e_lista_affiancati_e_sul_telefono_uno_sotto_l_altro(
    page: Page, indirizzo: str
) -> None:
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(indirizzo)
    codice = page.locator("#codice").bounding_box()
    lista = page.locator("#risultati").bounding_box()
    assert codice and lista
    assert lista["x"] > codice["x"] + codice["width"]
    page.set_viewport_size({"width": 390, "height": 800})
    codice = page.locator("#codice").bounding_box()
    lista = page.locator("#risultati").bounding_box()
    assert codice and lista
    assert lista["y"] > codice["y"] + codice["height"]


def test_le_etichette_dei_tre_tipi_hanno_i_loro_colori(
    page: Page, indirizzo: str
) -> None:
    page.emulate_media(color_scheme="light")
    page.goto(indirizzo)
    # Una voce per tipo, copiata dal modello come farà il JavaScript.
    page.evaluate(
        """() => {
        for (const tipo of ["errore", "si-rompe", "stile"]) {
            const voce = document.querySelector("#modello-voce").content
                .firstElementChild.cloneNode(true);
            voce.classList.add(tipo);
            voce.id = "voce-" + tipo;
            document.querySelector("#voci").append(voce);
        }
    }"""
    )
    attesi = {
        "errore": "rgb(168, 32, 26)",
        "si-rompe": "rgb(154, 59, 0)",
        "stile": "rgb(107, 83, 0)",
    }
    for tipo, atteso in attesi.items():
        assert colore(page, f"#voce-{tipo} .etichetta", "color") == atteso


def test_uno_script_scritto_nella_pagina_non_parte(
    page: Page, indirizzo: str, problemi: list[str]
) -> None:
    # La regola di sicurezza blocca il codice scritto dentro l'HTML: se qualcuno
    # riuscisse a infilarne uno nella pagina, il browser non lo eseguirebbe.
    page.goto(indirizzo)
    page.evaluate(
        """() => {
        const s = document.createElement("script");
        s.textContent = "document.body.dataset.eseguito = 'si'";
        document.body.append(s);
    }"""
    )
    assert page.evaluate("document.body.dataset.eseguito") is None
    assert any("Content Security Policy" in p for p in problemi)


def simbolo_del_tema(page: Page) -> str:
    simbolo: str = page.locator("#cambia-tema").evaluate(
        "e => getComputedStyle(e, '::before').content"
    )
    return simbolo


def test_il_bottone_del_tema_mostra_dove_porta(page: Page, indirizzo: str) -> None:
    # Nel tema chiaro la luna (porta allo scuro), nel tema scuro il sole.
    page.emulate_media(color_scheme="light")
    page.goto(indirizzo)
    assert simbolo_del_tema(page) == '"☾"'
    page.evaluate("document.documentElement.dataset.tema = 'scuro'")
    assert simbolo_del_tema(page) == '"☀"'
    page.emulate_media(color_scheme="dark")
    page.evaluate("delete document.documentElement.dataset.tema")
    assert simbolo_del_tema(page) == '"☀"'
    page.evaluate("document.documentElement.dataset.tema = 'chiaro'")
    assert simbolo_del_tema(page) == '"☾"'
