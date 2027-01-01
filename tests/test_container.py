"""L'immagine Docker: parte, risponde e si ferma bene, come farà online.

Questi test usano un'immagine già costruita, con il nome scritto in IMMAGINE:

    docker build -t correttore .
    IMMAGINE=correttore pytest tests/test_container.py

Senza IMMAGINE si saltano (nel resto della suite non serve Docker). La CI
costruisce l'immagine e li fa girare tutti.
"""

import json
import os
import subprocess
import time
import urllib.request
from collections.abc import Iterator

import pytest

IMMAGINE = os.environ.get("IMMAGINE", "")
pytestmark = pytest.mark.skipif(not IMMAGINE, reason="serve IMMAGINE=<immagine>")

# Tempo massimo per diventare "healthy": largo, perché conta solo che ci
# arrivi, non quanto ci mette (nessun test dipende dalla velocità della macchina).
ATTESA_MASSIMA = 120


def prova_docker(*argomenti: str) -> subprocess.CompletedProcess[str]:
    """Un comando docker che può anche fallire: il test guarda com'è andato."""
    return subprocess.run(
        ["docker", *argomenti], capture_output=True, text=True, check=False
    )


def docker(*argomenti: str) -> str:
    """Un comando docker che deve riuscire: restituisce quello che scrive."""
    fatto = prova_docker(*argomenti)
    assert fatto.returncode == 0, fatto.stderr
    return fatto.stdout.strip()


def avvia(*opzioni: str, porta_interna: str = "8000") -> tuple[str, str]:
    """Avvia un contenitore e aspetta che Docker lo dica sano.

    Restituisce il suo id e l'indirizzo (porta scelta a caso da Docker).
    """
    contenitore = docker(
        "run", "-d", "-p", f"127.0.0.1::{porta_interna}", *opzioni, IMMAGINE
    )
    fine = time.monotonic() + ATTESA_MASSIMA
    stato = ""
    while time.monotonic() < fine:
        stato = docker("inspect", "-f", "{{.State.Health.Status}}", contenitore)
        if stato != "starting":
            break
        time.sleep(0.5)
    assert stato == "healthy", docker("logs", contenitore)
    porta = docker("port", contenitore, porta_interna).split(":")[-1]
    return contenitore, f"http://127.0.0.1:{porta}"


def chiedi(url: str, corpo: dict[str, str] | None = None) -> tuple[int, str, str]:
    """Stato, Content-Security-Policy e testo della risposta."""
    dati = None if corpo is None else json.dumps(corpo).encode()
    richiesta = urllib.request.Request(
        url, data=dati, headers={"Content-Type": "application/json"}
    )
    # Senza proxy: il contenitore è su questa macchina.
    apri = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    with apri(richiesta, timeout=10) as risposta:
        return (
            risposta.status,
            risposta.headers.get("Content-Security-Policy", ""),
            risposta.read().decode(),
        )


@pytest.fixture(scope="module")
def avviato() -> Iterator[tuple[str, str]]:
    contenitore, indirizzo = avvia()
    yield contenitore, indirizzo
    docker("rm", "-f", contenitore)


def test_risponde_come_l_app(avviato: tuple[str, str]) -> None:
    _, indirizzo = avviato
    assert chiedi(f"{indirizzo}/healthz")[2] == '{"status":"ok"}'
    stato, _, testo = chiedi(f"{indirizzo}/correggi", {"codice": "print(1"})
    assert stato == 200
    risposta = json.loads(testo)
    assert risposta["valido"] is False
    assert risposta["voci"][0]["riga"] == 1


def test_la_pagina_e_i_file_statici(avviato: tuple[str, str]) -> None:
    _, indirizzo = avviato
    stato, regole, testo = chiedi(f"{indirizzo}/")
    assert stato == 200
    assert "default-src 'self'" in regole
    assert "<textarea" in testo
    for file in ("stile.css", "tema.js", "pagina.js", "logica.js", "icona.svg"):
        assert chiedi(f"{indirizzo}/statici/{file}")[0] == 200


def test_gira_senza_essere_root_e_non_puo_cambiare_il_codice(
    avviato: tuple[str, str],
) -> None:
    contenitore, _ = avviato
    assert docker("exec", contenitore, "id", "-un") == "app"
    prova = prova_docker("exec", contenitore, "touch", "/app/app/main.py")
    assert prova.returncode != 0
    assert "Permission denied" in prova.stderr


def test_nell_immagine_c_e_solo_l_app(avviato: tuple[str, str]) -> None:
    contenitore, _ = avviato
    assert docker("exec", contenitore, "ls", "-A", "/app").split() == [
        "app",
        "requirements.txt",
    ]
    # Niente cartelle __pycache__ copiate dal computer di chi costruisce.
    assert docker("exec", contenitore, "find", "/app", "-name", "__pycache__") == ""


def test_la_porta_arriva_da_port() -> None:
    # Render dice all'app su quale porta ascoltare con la variabile PORT.
    contenitore, indirizzo = avvia("-e", "PORT=9000", porta_interna="9000")
    try:
        assert chiedi(f"{indirizzo}/healthz")[0] == 200
    finally:
        docker("rm", "-f", contenitore)


def test_si_ferma_bene() -> None:
    contenitore, _ = avvia()
    try:
        # uvicorn è il processo 1: riceve lui il segnale di stop.
        comando = docker("exec", contenitore, "cat", "/proc/1/cmdline")
        assert comando.split("\0")[1] == "/usr/local/bin/uvicorn"
        # Con 60 secondi di tempo: se si chiude da solo esce con 0; se Docker
        # lo deve uccidere (segnale ignorato) esce con 137.
        docker("stop", "-t", "60", contenitore)
        assert docker("inspect", "-f", "{{.State.ExitCode}}", contenitore) == "0"
        # uvicorn scrive i suoi messaggi su stderr.
        assert "Shutting down" in prova_docker("logs", contenitore).stderr
    finally:
        docker("rm", "-f", contenitore)
