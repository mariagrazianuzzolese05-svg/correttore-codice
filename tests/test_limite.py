from fastapi.testclient import TestClient
from starlette.requests import Request

from app.limite import (
    FINESTRA_SECONDI,
    RICHIESTE_AL_MINUTO,
    LimiteRichieste,
    ip_del_cliente,
)
from app.main import app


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


def test_la_ventunesima_correzione_da_429() -> None:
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


def test_healthz_non_ha_limite() -> None:
    client = TestClient(app)
    for _ in range(25):
        assert client.get("/healthz").status_code == 200
