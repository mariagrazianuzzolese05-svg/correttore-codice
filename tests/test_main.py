import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.correttore import LINK, TROPPO_COMPLESSO, controlla_sintassi
from app.grandezza import MAX_CARATTERI
from app.main import ORDINE, app
from app.sintassi import SPIEGAZIONI

client = TestClient(app)


def test_healthz_risponde_ok() -> None:
    risposta = client.get("/healthz")
    assert risposta.status_code == 200
    assert risposta.json() == {"status": "ok"}


def test_codice_giusto_nessun_errore() -> None:
    risposta = client.post(
        "/correggi", json={"codice": "def somma(a, b):\n    return a + b\n"}
    )
    assert risposta.status_code == 200
    assert risposta.json() == {"valido": True, "voci": []}


def test_mancano_i_due_punti_errore_alla_riga_1() -> None:
    risposta = client.post("/correggi", json={"codice": "def f()\n    return 1\n"})
    dati = risposta.json()
    assert risposta.status_code == 200
    assert dati["valido"] is False
    assert dati["voci"] == [
        {
            "riga": 1,
            "colonna": 8,
            "tipo": "errore",
            "regola": "sintassi",
            "messaggio": SPIEGAZIONI["due punti"].messaggio,
            "messaggio_python": "expected ':'",
            "perche": SPIEGAZIONI["due punti"].perche,
            "testo_riga": "def f()",
            "correzione": {
                "da_riga": 1,
                "a_riga": 1,
                "prima": "def f()",
                "dopo": "def f():",
            },
            "esempio": None,
            "link": LINK,
        }
    ]


def test_indentazione_sbagliata_errore_alla_riga_2() -> None:
    risposta = client.post("/correggi", json={"codice": "def f():\nreturn 1\n"})
    dati = risposta.json()
    assert dati["valido"] is False
    assert dati["voci"][0]["riga"] == 2


def test_codice_vuoto_da_422() -> None:
    risposta = client.post("/correggi", json={"codice": ""})
    assert risposta.status_code == 422


def test_codice_troppo_lungo_da_422() -> None:
    risposta = client.post("/correggi", json={"codice": "x" * (MAX_CARATTERI + 1)})
    assert risposta.status_code == 422


def test_il_codice_non_viene_mai_eseguito(tmp_path: Path) -> None:
    file_spia = tmp_path / "spia.txt"
    codice = f"open({str(file_spia)!r}, 'w').write('eseguito!')\n"
    risposta = client.post("/correggi", json={"codice": codice})
    assert risposta.json()["valido"] is True
    assert not file_spia.exists()


def test_codice_annidato_troppo_non_fa_crollare() -> None:
    errori = controlla_sintassi("(" * 5000)
    assert len(errori) == 1


def test_codice_troppo_complesso_da_messaggio_chiaro() -> None:
    errori = controlla_sintassi("-" * 19_999 + "1")
    assert len(errori) == 1
    assert errori[0].model_dump() == {
        "riga": None,
        "colonna": None,
        "tipo": "errore",
        "regola": "sintassi",
        "messaggio": TROPPO_COMPLESSO,
        "messaggio_python": None,
        "perche": None,
        "testo_riga": "",
        "correzione": None,
        "esempio": None,
        "link": LINK,
    }


def test_testo_riga_tiene_gli_spazi_in_fondo() -> None:
    errori = controlla_sintassi("def f()   \n    return 1\n")
    assert errori[0].testo_riga == "def f()   "


def test_testo_riga_che_finisce_con_x_resta_intera() -> None:
    errori = controlla_sintassi("if True X\n")
    assert errori[0].testo_riga == "if True X"


def test_errore_senza_testo_della_riga_da_testo_vuoto() -> None:
    errori = controlla_sintassi("x = 1\0\n")
    assert len(errori) == 1
    assert errori[0].testo_riga == ""


def test_byte_non_utf8_da_400() -> None:
    risposta = client.post(
        "/correggi",
        content=b'{"codice": "\xff"}',
        headers={"content-type": "application/json"},
    )
    assert risposta.status_code == 400


def test_json_troncato_da_422() -> None:
    risposta = client.post(
        "/correggi",
        content=b'{"codice": ',
        headers={"content-type": "application/json"},
    )
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["type"] == "json_invalid"


def test_codice_valido_con_consiglio() -> None:
    risposta = client.post("/correggi", json={"codice": "import os\n"})
    dati = risposta.json()
    assert dati["valido"] is True
    assert [v["regola"] for v in dati["voci"]] == ["F401"]


def test_con_errori_di_sintassi_niente_consigli() -> None:
    risposta = client.post("/correggi", json={"codice": "import os\ndef f()\n"})
    dati = risposta.json()
    assert dati["valido"] is False
    assert [v["regola"] for v in dati["voci"]] == ["sintassi"]


def test_il_livello_scelto_cambia_i_consigli() -> None:
    codice = "def Somma():\n    return 1\n"
    base = client.post("/correggi", json={"codice": codice})
    intermedio = client.post(
        "/correggi", json={"codice": codice, "livello": "intermedio"}
    )
    assert base.json()["voci"] == []
    assert [v["regola"] for v in intermedio.json()["voci"]] == ["N802"]


def test_livello_che_non_esiste_da_422() -> None:
    risposta = client.post(
        "/correggi", json={"codice": "x = 1\n", "livello": "esperto"}
    )
    assert risposta.status_code == 422


def test_codice_di_un_solo_carattere_viene_accettato() -> None:
    risposta = client.post("/correggi", json={"codice": "x"})
    assert risposta.status_code == 200
    assert risposta.json()["valido"] is True


# Errori che ast.parse non vede: Python li trova quando compila, prima di eseguire.
ERRORI_CHE_AST_NON_VEDE = [
    "return 5\n",
    "break\n",
    "def f(a, a):\n    pass\n",
    "nonlocal x\n",
    "def f():\n    x = 1\n    global x\n",
    "await f()\n",
    "yield 1\n",
]


@pytest.mark.parametrize("codice", ERRORI_CHE_AST_NON_VEDE)
def test_stesso_errore_che_da_python(codice: str) -> None:
    with pytest.raises(SyntaxError) as errore_di_python:
        compile(codice, "<codice>", "exec", dont_inherit=True)
    risposta = client.post("/correggi", json={"codice": codice})
    assert risposta.json()["valido"] is False
    assert risposta.json()["voci"][0]["messaggio_python"] == errore_di_python.value.msg


def test_gli_avvisi_di_python_diventano_consigli_non_errori() -> None:
    codice = 'x = "\\d"\nif x is 1:\n    pass\n'
    dati = client.post("/correggi", json={"codice": codice}).json()
    assert dati["valido"] is True
    assert [v["regola"] for v in dati["voci"]] == ["W605", "F632"]


def test_gli_avvisi_non_finiscono_nel_log_del_server() -> None:
    # Fuori da pytest, come gira l'app online: nessun avviso scritto in stderr.
    programma = (
        "from app.correttore import controlla_sintassi; "
        "print(controlla_sintassi('x = \"\\\\d\"'))"
    )
    risultato = subprocess.run(
        [sys.executable, "-c", programma], capture_output=True, text=True, check=True
    )
    assert risultato.stdout == "[]\n"
    assert risultato.stderr == ""


def test_gli_avvisi_senza_consiglio_arrivano_in_inglese() -> None:
    codice = 'x = 1\ny = "\\d" + [1, 2](3)\n'
    risposta = client.post("/correggi", json={"codice": codice})
    assert risposta.status_code == 200
    dati = risposta.json()
    assert dati["valido"] is True
    # In ordine di riga e, sulla stessa riga, di colonna (Python dice sempre 1).
    assert [(v["riga"], v["colonna"], v["regola"]) for v in dati["voci"]] == [
        (2, 1, "python"),
        (2, 6, "W605"),
    ]
    assert dati["voci"][0]["messaggio_python"].startswith(
        "'list' object is not callable"
    )


def test_prima_cosa_si_rompe_poi_i_consigli_poi_per_riga() -> None:
    codice = "import os\nimport re\n\n\ndef f(x=[]):\n    return x == None\n"
    dati = client.post("/correggi", json={"codice": codice}).json()
    assert [(v["tipo"], v["riga"], v["regola"]) for v in dati["voci"]] == [
        ("si rompe", 5, "B006"),
        ("stile", 1, "F401"),
        ("stile", 2, "F401"),
        ("stile", 6, "E711"),
    ]


def test_sulla_stessa_riga_prima_la_colonna_piu_a_sinistra() -> None:
    codice = "def f(x):\n    return x == None, x == True\n"
    dati = client.post("/correggi", json={"codice": codice}).json()
    assert [(v["colonna"], v["regola"]) for v in dati["voci"]] == [
        (17, "E711"),
        (23, "E712"),
    ]


def test_ordine_dei_tipi() -> None:
    assert ORDINE == {"errore": 0, "si rompe": 1, "stile": 2}


def test_il_limite_e_100_000_caratteri() -> None:
    assert MAX_CARATTERI == 100_000
    risposta = client.post("/correggi", json={"codice": "x" * MAX_CARATTERI})
    assert risposta.status_code == 200


def test_un_file_di_2000_righe_viene_corretto() -> None:
    riga = "totale = totale + prezzo * quantita\n"
    codice = "totale = prezzo = quantita = 0\n" + riga * 1_999
    assert len(codice) <= MAX_CARATTERI
    risposta = client.post("/correggi", json={"codice": codice})
    assert risposta.status_code == 200
    assert risposta.json() == {"valido": True, "voci": []}
