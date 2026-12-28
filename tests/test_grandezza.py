import asyncio
import json
from collections.abc import Iterator, MutableMapping
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.grandezza import MAX_BYTE, MAX_CARATTERI, MESSAGGIO, LimiteGrandezza
from app.main import app

client = TestClient(app)
JSON = {"content-type": "application/json"}


def test_valore_scelto() -> None:
    assert MAX_CARATTERI == 100_000
    assert MAX_BYTE == 12 * 100_000 + 1024
    assert MESSAGGIO == (
        "La richiesta è troppo grande: il codice può avere al massimo "
        "100.000 caratteri."
    )


def test_richiesta_dichiarata_troppo_grande_da_413() -> None:
    corpo = b"x" * (MAX_BYTE + 1)
    risposta = client.post("/correggi", content=corpo, headers=JSON)
    assert risposta.status_code == 413
    assert risposta.json() == {"detail": MESSAGGIO}


def test_al_massimo_esatto_non_da_413() -> None:
    corpo = b"x" * MAX_BYTE
    assert client.post("/correggi", content=corpo, headers=JSON).status_code == 422


def a_pezzi(totale: int) -> Iterator[bytes]:
    # Senza content-length: il client non dice quanto è grande.
    pezzo = 10_000
    for inizio in range(0, totale, pezzo):
        yield b"x" * min(pezzo, totale - inizio)


def test_richiesta_a_pezzi_troppo_grande_da_413() -> None:
    risposta = client.post("/correggi", content=a_pezzi(MAX_BYTE + 1), headers=JSON)
    assert risposta.request.headers.get("content-length") is None
    assert risposta.status_code == 413
    assert risposta.json() == {"detail": MESSAGGIO}


def test_richiesta_a_pezzi_al_massimo_esatto_non_da_413() -> None:
    risposta = client.post("/correggi", content=a_pezzi(MAX_BYTE), headers=JSON)
    assert risposta.status_code == 422


def test_il_codice_piu_pesante_possibile_passa() -> None:
    # 100.000 emoji scritte nel JSON come \ud83d\ude00: 12 byte l'una.
    corpo = json.dumps({"codice": "😀" * MAX_CARATTERI})
    assert len(corpo.encode()) > 12 * MAX_CARATTERI
    assert client.post("/correggi", content=corpo, headers=JSON).status_code == 200


class AppFinta:
    """Un'app che legge tutto il corpo, un pezzo alla volta, e risponde."""

    def __init__(self) -> None:
        self.scope: Any = None
        self.pezzi: list[bytes] = []

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        self.scope = scope
        while True:
            messaggio = await receive()
            self.pezzi.append(messaggio["body"])
            if not messaggio["more_body"]:
                break
        await send({"type": "fatto"})


def chiama(scope: MutableMapping[str, Any], pezzi: list[bytes]) -> AppFinta:
    interna = AppFinta()
    da_mandare = list(pezzi)
    inviati: list[Any] = []

    async def receive() -> dict[str, Any]:
        pezzo = da_mandare.pop(0)
        return {"type": "http.request", "body": pezzo, "more_body": bool(da_mandare)}

    async def send(messaggio: Any) -> None:
        inviati.append(messaggio)

    asyncio.run(LimiteGrandezza(interna, massimo=10)(scope, receive, send))
    assert inviati == [{"type": "fatto"}]
    return interna


def test_le_richieste_non_http_passano_senza_controlli() -> None:
    interna = chiama({"type": "lifespan"}, [b"x" * 11])
    assert interna.scope == {"type": "lifespan"}
    assert interna.pezzi == [b"x" * 11]


def test_content_length_non_numerico_non_fa_crollare() -> None:
    scope = {"type": "http", "headers": [(b"content-length", b"abc")]}
    assert chiama(scope, [b"x" * 10]).pezzi == [b"x" * 10]


def test_dichiarata_troppo_grande_si_ferma_prima_di_leggere() -> None:
    scope = {"type": "http", "headers": [(b"content-length", b"11")]}
    with pytest.raises(HTTPException) as errore:
        chiama(scope, [b"x"])
    assert errore.value.status_code == 413
    assert errore.value.detail == MESSAGGIO


def test_dichiarata_al_massimo_esatto_passa() -> None:
    scope = {"type": "http", "headers": [(b"content-length", b"10")]}
    assert chiama(scope, [b"x" * 10]).pezzi == [b"x" * 10]


def test_i_pezzi_si_sommano() -> None:
    scope = {"type": "http", "headers": []}
    with pytest.raises(HTTPException) as errore:
        chiama(scope, [b"x" * 6, b"x" * 5])
    assert errore.value.status_code == 413


def test_pezzi_fino_al_massimo_esatto_passano() -> None:
    scope = {"type": "http", "headers": []}
    assert chiama(scope, [b"x" * 6, b"x" * 4]).pezzi == [b"x" * 6, b"x" * 4]
