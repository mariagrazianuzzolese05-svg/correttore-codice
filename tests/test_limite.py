import inspect

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.limite import (
    FINESTRA_SECONDI,
    MAX_PERSONE_IN_MEMORIA,
    RICHIESTE_AL_MINUTO,
    LimiteRichieste,
    ip_del_cliente,
)
from app.main import app, controlla_limite, limite


class OrologioFinto:
    """Un orologio che va avanti solo quando lo diciamo noi."""

    def __init__(self) -> None:
        self.adesso = 1000.0

    def __call__(self) -> float:
        return self.adesso


def nuovo_limite() -> tuple[LimiteRichieste, OrologioFinto]:
    orologio = OrologioFinto()
    return LimiteRichieste(massimo=3, finestra=60, orologio=orologio), orologio


def test_valori_scelti() -> None:
    assert RICHIESTE_AL_MINUTO == 20
    assert FINESTRA_SECONDI == 60
    assert MAX_PERSONE_IN_MEMORIA == 10_000


def test_fino_al_massimo_passano_poi_si_aspetta() -> None:
    limite, _ = nuovo_limite()
    assert [limite.attesa("anna") for _ in range(3)] == [0, 0, 0]
    assert limite.attesa("anna") == 60


def test_secondi_da_aspettare_arrotondati_in_su() -> None:
    limite, orologio = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
    orologio.adesso += 59.5
    assert limite.attesa("anna") == 1


def test_dopo_la_finestra_si_riparte() -> None:
    limite, orologio = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
    orologio.adesso += 60
    assert limite.attesa("anna") == 0


def test_al_confine_della_finestra_la_richiesta_conta() -> None:
    limite, orologio = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
    orologio.adesso += 60
    assert [limite.attesa("anna") for _ in range(3)] == [0, 0, 0]
    assert limite.attesa("anna") == 60


def test_si_aspetta_la_richiesta_piu_vecchia() -> None:
    limite, orologio = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
        orologio.adesso += 10
    assert limite.attesa("anna") == 30


def test_la_richiesta_fermata_non_conta() -> None:
    limite, orologio = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
    orologio.adesso += 30
    assert limite.attesa("anna") == 30
    orologio.adesso += 30
    assert [limite.attesa("anna") for _ in range(3)] == [0, 0, 0]


def test_ogni_persona_ha_il_suo_conteggio() -> None:
    limite, _ = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
    assert limite.attesa("anna") > 0
    assert limite.attesa("bruno") == 0


def test_azzera_cancella_i_conteggi() -> None:
    limite, _ = nuovo_limite()
    for _ in range(3):
        limite.attesa("anna")
    limite.azzera()
    assert limite.attesa("anna") == 0


def test_chi_non_torna_viene_tolto_dalla_memoria() -> None:
    orologio = OrologioFinto()
    limite = LimiteRichieste(massimo=3, finestra=60, orologio=orologio, max_persone=2)
    for chi in ["anna", "bruno", "carla"]:
        limite.attesa(chi)
    orologio.adesso += 60
    limite.attesa("dario")
    assert set(limite._richieste) == {"dario"}


def test_chi_e_ancora_attivo_resta_in_memoria() -> None:
    orologio = OrologioFinto()
    limite = LimiteRichieste(massimo=3, finestra=60, orologio=orologio, max_persone=2)
    limite.attesa("anna")
    orologio.adesso += 30
    limite.attesa("bruno")
    limite.attesa("carla")
    orologio.adesso += 30
    limite.attesa("dario")
    assert set(limite._richieste) == {"bruno", "carla", "dario"}


def test_sotto_il_massimo_di_persone_non_si_pulisce() -> None:
    orologio = OrologioFinto()
    limite = LimiteRichieste(massimo=3, finestra=60, orologio=orologio, max_persone=2)
    limite.attesa("anna")
    limite.attesa("bruno")
    orologio.adesso += 60
    limite.attesa("carla")
    assert set(limite._richieste) == {"anna", "bruno", "carla"}


def test_ip_del_cliente() -> None:
    con_client = Request({"type": "http", "client": ("203.0.113.7", 5000)})
    senza_client = Request({"type": "http", "client": None})
    assert ip_del_cliente(con_client) == "203.0.113.7"
    assert ip_del_cliente(senza_client) == "sconosciuto"


def test_ip_falso_nell_intestazione_non_viene_usato() -> None:
    richiesta = Request(
        {
            "type": "http",
            "client": ("203.0.113.7", 5000),
            "headers": [(b"x-forwarded-for", b"1.2.3.4")],
        }
    )
    assert ip_del_cliente(richiesta) == "203.0.113.7"


def test_la_ventunesima_correzione_da_429(monkeypatch: pytest.MonkeyPatch) -> None:
    # Orologio fermo: il risultato non dipende da quanto ci mettono le 20 correzioni.
    monkeypatch.setattr(limite, "orologio", OrologioFinto())
    client = TestClient(app)
    for _ in range(20):
        assert client.post("/correggi", json={"codice": "x = 1\n"}).status_code == 200
    risposta = client.post("/correggi", json={"codice": "x = 1\n"})
    assert risposta.status_code == 429
    assert risposta.headers["Retry-After"] == "60"
    assert risposta.json() == {
        "detail": "Hai fatto troppe correzioni in poco tempo: riprova tra 60 secondi."
    }


def test_due_persone_diverse_non_si_bloccano_a_vicenda() -> None:
    anna = TestClient(app, client=("203.0.113.1", 5000))
    bruno = TestClient(app, client=("203.0.113.2", 5000))
    for _ in range(20):
        anna.post("/correggi", json={"codice": "x = 1\n"})
    assert anna.post("/correggi", json={"codice": "x = 1\n"}).status_code == 429
    assert bruno.post("/correggi", json={"codice": "x = 1\n"}).status_code == 200


def test_il_controllo_gira_una_richiesta_alla_volta() -> None:
    # async def: FastAPI non la esegue in thread paralleli, quindi due richieste
    # nello stesso istante non leggono insieme lo stesso conteggio.
    assert inspect.iscoroutinefunction(controlla_limite)


def test_healthz_non_ha_limite() -> None:
    client = TestClient(app)
    for _ in range(25):
        assert client.get("/healthz").status_code == 200
