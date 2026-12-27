import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.correttore import controlla_sintassi
from app.main import MAX_CARATTERI, app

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
    assert risposta.json() == {"valido": True, "errori": [], "consigli": []}


def test_mancano_i_due_punti_errore_alla_riga_1() -> None:
    risposta = client.post("/correggi", json={"codice": "def f()\n    return 1\n"})
    dati = risposta.json()
    assert risposta.status_code == 200
    assert dati["valido"] is False
    assert dati["errori"][0] == {
        "riga": 1,
        "colonna": 8,
        "messaggio": "expected ':'",
        "testo_riga": "def f()",
    }


def test_indentazione_sbagliata_errore_alla_riga_2() -> None:
    risposta = client.post("/correggi", json={"codice": "def f():\nreturn 1\n"})
    dati = risposta.json()
    assert dati["valido"] is False
    assert dati["errori"][0]["riga"] == 2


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
    assert errori[0].messaggio == "Codice troppo complesso o non leggibile"
    assert errori[0].riga is None


def test_testo_riga_tiene_gli_spazi_in_fondo() -> None:
    errori = controlla_sintassi("def f()   \n    return 1\n")
    assert errori[0].testo_riga == "def f()   "


def test_testo_riga_che_finisce_con_x_resta_intera() -> None:
    errori = controlla_sintassi("if True X\n")
    assert errori[0].testo_riga == "if True X"


def test_errore_senza_testo_della_riga_da_none() -> None:
    errori = controlla_sintassi("x = 1\0\n")
    assert len(errori) == 1
    assert errori[0].testo_riga is None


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
    assert dati["errori"] == []
    assert [c["regola"] for c in dati["consigli"]] == ["F401"]


def test_con_errori_di_sintassi_niente_consigli() -> None:
    risposta = client.post("/correggi", json={"codice": "import os\ndef f()\n"})
    dati = risposta.json()
    assert dati["valido"] is False
    assert len(dati["errori"]) == 1
    assert dati["consigli"] == []


def test_il_livello_scelto_cambia_i_consigli() -> None:
    codice = "def Somma():\n    return 1\n"
    base = client.post("/correggi", json={"codice": codice})
    intermedio = client.post(
        "/correggi", json={"codice": codice, "livello": "intermedio"}
    )
    assert base.json()["consigli"] == []
    assert [c["regola"] for c in intermedio.json()["consigli"]] == ["N802"]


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
    assert risposta.json()["errori"][0]["messaggio"] == errore_di_python.value.msg


def test_gli_avvisi_di_python_diventano_consigli_non_errori() -> None:
    codice = 'x = "\\d"\nif x is 1:\n    pass\n'
    dati = client.post("/correggi", json={"codice": codice}).json()
    assert dati["valido"] is True
    assert [c["regola"] for c in dati["consigli"]] == ["W605", "F632"]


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
    assert [(c["riga"], c["colonna"], c["regola"]) for c in dati["consigli"]] == [
        (2, 1, "python"),
        (2, 6, "W605"),
    ]
    assert dati["consigli"][0]["messaggio"].startswith("'list' object is not callable")
