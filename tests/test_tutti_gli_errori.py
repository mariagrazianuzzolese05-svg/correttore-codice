"""Tutti gli errori di sintassi, non solo il primo, e i consigli che restano veri."""

import pytest
from fastapi.testclient import TestClient

from app.consigli import chiedi_a_ruff, consigli_di_stile, righe_sbagliate_per_ruff
from app.correttore import MAX_ERRORI, controlla_tutto, segnaposto
from app.correzioni import DIPENDONO_DAI_NOMI, da_mostrare
from app.main import app
from app.sintassi import FINE_DEL_CODICE, e_un_errore_vero
from app.voci import Correzione, Voce

client = TestClient(app)


def errori(codice: str) -> list[tuple[int | None, str | None]]:
    return [(e.riga, e.messaggio_python) for e in controlla_tutto(codice).errori]


def voci(codice: str, livello: str = "principiante") -> list[tuple[str, int, str]]:
    dati = client.post("/correggi", json={"codice": codice, "livello": livello}).json()
    return [(v["tipo"], v["riga"], v["regola"]) for v in dati["voci"]]


def test_tre_errori_tutti_insieme_con_i_consigli() -> None:
    codice = "import os\nprint 'ciao'\nx = [1 2]\ndef f(y=[])\n    return y == None\n"
    assert voci(codice) == [
        ("errore", 2, "sintassi"),
        ("errore", 3, "sintassi"),
        ("errore", 4, "sintassi"),
        ("si rompe", 4, "B006"),
        ("stile", 1, "F401"),
        ("stile", 5, "E711"),
    ]


def test_gli_errori_arrivano_nell_ordine_in_cui_python_li_trova() -> None:
    assert errori("x = [1 2]\nreturn 5\nbreak\n") == [
        (1, "invalid syntax. Perhaps you forgot a comma?"),
        (2, "'return' outside function"),
        (3, "'break' outside loop"),
    ]


def test_il_codice_letto_ha_le_correzioni_e_le_righe_messe_da_parte() -> None:
    controllo = controlla_tutto("print 'ciao'\nx = [1 2]\ny = 1\n")
    assert controllo.codice_letto == "print('ciao')\npass\ny = 1\n"
    assert controllo.messe_da_parte == {2}


def test_senza_errori_il_codice_letto_e_quello_scritto() -> None:
    controllo = controlla_tutto("x = 1\r\ny = 2\n")
    assert controllo.errori == []
    assert controllo.codice_letto == "x = 1\ny = 2\n"
    assert controllo.messe_da_parte == set()


def test_una_conseguenza_del_primo_errore_non_si_mostra() -> None:
    # Mettere da parte `  2 3)` lascia aperta la parentesi della riga 1: Python
    # lo direbbe, ma Ruff sul codice scritto non lo vede, quindi non è vero.
    controllo = controlla_tutto("x = foo(1,\n  2 3)\ny = 1\n")
    assert [e.riga for e in controllo.errori] == [2]
    assert controllo.codice_letto is None


def test_una_parentesi_mai_chiusa_dopo_si_mostra() -> None:
    # Ruff la vede a fine codice, Python sulla riga della parentesi.
    assert errori("x = [1 2]\ny = (1,\n") == [
        (1, "invalid syntax. Perhaps you forgot a comma?"),
        (2, "'(' was never closed"),
    ]


def test_lo_stesso_errore_due_volte_non_si_mostra() -> None:
    # Una riga già cambiata che dà ancora errore: ci si ferma.
    controllo = controlla_tutto("x = [1 2]\nreturn\n")
    assert len(controllo.errori) == 2
    lavoro = controlla_tutto("if x = 1 = 2:\n    pass\n")
    assert [e.riga for e in lavoro.errori] == [1]


def test_al_massimo_max_errori() -> None:
    controllo = controlla_tutto("x = [1 2]\n" * (MAX_ERRORI + 5))
    assert len(controllo.errori) == MAX_ERRORI == 20
    assert controllo.codice_letto is None


def test_esattamente_max_errori_e_poi_si_legge() -> None:
    controllo = controlla_tutto("x = [1 2]\n" * MAX_ERRORI)
    assert len(controllo.errori) == MAX_ERRORI
    assert controllo.codice_letto is None
    controllo = controlla_tutto("x = [1 2]\n" * (MAX_ERRORI - 1))
    assert len(controllo.errori) == MAX_ERRORI - 1
    assert controllo.codice_letto == "pass\n" * (MAX_ERRORI - 1)


def test_carattere_nullo_senza_riga_ci_si_ferma() -> None:
    controllo = controlla_tutto("x = [1 2]\nx\x00 = 1\n")
    [voce] = controllo.errori
    assert voce.riga is None
    assert controllo.codice_letto is None


def test_dopo_il_primo_errore_codice_che_non_si_compila() -> None:
    controllo = controlla_tutto("x = [1 2]\n" + "-" * 19999 + "1\n")
    assert [e.riga for e in controllo.errori] == [1]
    assert controllo.codice_letto is None


@pytest.mark.parametrize(
    ("righe", "riga", "dopo"),
    [
        (["x = [1 2]", "y = 1"], 1, "pass"),
        (["x = [1 2]"], 1, "pass"),
        (["if x y:  "], 1, "if True:"),
        (["while(a b):", "    break"], 1, "while True:"),
        (["", "    x = 1"], 1, "if True:"),
        (["    x = [1 2]"], 1, "    pass"),
        (["if x y:", "    pass"], 1, "if True:"),
        (["if x y", "    pass"], 1, "if True:"),
        (["if x y:"], 1, "if True:"),
        (["if x y", "", "    pass"], 1, "if True:"),
        (["  def f(a b):", "    return a"], 1, "  def _riga_1():"),
        (["async def f(a b):", "    await g()"], 1, "async def _riga_1():"),
        (["x = 1", "class A(x y):", "    pass"], 2, "class _Riga2:"),
        (["for i in a b:", "    break"], 1, "while True:"),
        (["while a b:", "    continue"], 1, "while True:"),
        ([":", "    pass"], 1, "if True:"),
        (["    x y", "z"], 1, "    pass"),
    ],
)
def test_segnaposto(righe: list[str], riga: int, dopo: str) -> None:
    assert segnaposto(righe, riga) == dopo


@pytest.mark.parametrize(
    "codice",
    [
        "if x:\n    pass\nelse:\n    pass\nelif y:\n    pass\n",
        "def f(a b):\n    return a\n",
        "async def f(a b):\n    await g()\n",
        "for i in a b:\n    break\n",
        "while a b:\n    continue\n",
        "class A(x y):\n    def m(self):\n        return self\n",
    ],
)
def test_il_blocco_messo_da_parte_non_crea_errori_finti(codice: str) -> None:
    controllo = controlla_tutto(codice)
    assert len(controllo.errori) == 1
    assert controllo.codice_letto is not None


def test_fine_del_codice_non_e_una_riga() -> None:
    # Le righe partono da 1: un valore così non si confonde con una riga vera.
    assert FINE_DEL_CODICE < 1


def test_righe_sbagliate_per_ruff() -> None:
    assert righe_sbagliate_per_ruff("x = [1 2]\ny = 1\nz = (1 2)\n") == {1, 3}
    assert righe_sbagliate_per_ruff("x = 1\n") == frozenset()
    # Parentesi mai chiusa: Ruff la vede dopo l'ultima riga.
    assert righe_sbagliate_per_ruff("x = [1 2]\ny = (1,\n") == {1, FINE_DEL_CODICE}
    assert righe_sbagliate_per_ruff("x = (1,") == {1}


def errore_su(riga: int, messaggio: str) -> SyntaxError:
    errore = SyntaxError(messaggio)
    errore.lineno = riga
    return errore


def test_e_un_errore_vero() -> None:
    rotto = "x = (\n"
    assert e_un_errore_vero(rotto, errore_su(1, "boh"), frozenset({1}))
    assert not e_un_errore_vero(rotto, errore_su(1, "boh"), frozenset({2}))
    mai_chiusa = errore_su(1, "'(' was never closed")
    assert e_un_errore_vero(rotto, mai_chiusa, frozenset({FINE_DEL_CODICE}))
    assert not e_un_errore_vero(rotto, mai_chiusa, frozenset())
    assert not e_un_errore_vero(rotto, errore_su(1, "boh"), frozenset({0}))
    # Si legge ma non si compila: l'errore viene da compile(), quindi è vero.
    assert e_un_errore_vero("return 1\n", errore_su(1, "boh"), frozenset())
    assert not e_un_errore_vero("-" * 19999 + "1", errore_su(1, "boh"), frozenset())


def voce(
    regola: str, riga: int, nome: str | None, correzione: Correzione | None
) -> Voce:
    v = Voce(
        riga=riga,
        colonna=1,
        tipo="stile",
        regola=regola,
        messaggio="",
        messaggio_python=None,
        perche=None,
        testo_riga="",
        correzione=correzione,
        esempio=None,
        link="",
    )
    v._nome = nome
    return v


RIGHE = ["import os, sys", "x = [1 2]  print(os.getcwd())", "y = 1", "z = 2"]


def test_da_mostrare_senza_righe_messe_da_parte_tutto() -> None:
    assert da_mostrare(voce("F401", 1, "os", None), set(), RIGHE)


def test_da_mostrare_niente_sulle_righe_messe_da_parte() -> None:
    assert not da_mostrare(voce("E711", 2, None, None), {2}, RIGHE)
    assert da_mostrare(voce("E711", 3, None, None), {2}, RIGHE)


def test_da_mostrare_niente_se_la_correzione_tocca_le_righe_messe_da_parte() -> None:
    def correzione(da: int, a: int) -> Correzione:
        return Correzione(da_riga=da, a_riga=a, prima="", dopo="")

    assert not da_mostrare(voce("SIM102", 1, None, correzione(1, 3)), {3}, RIGHE)
    assert not da_mostrare(voce("SIM102", 1, None, correzione(1, 3)), {1, 4}, RIGHE)
    assert not da_mostrare(voce("SIM102", 4, None, correzione(2, 4)), {2}, RIGHE)
    assert da_mostrare(voce("SIM102", 3, None, correzione(3, 4)), {2}, RIGHE)
    assert da_mostrare(voce("SIM102", 1, None, correzione(1, 1)), {2}, RIGHE)


def test_regole_dei_nomi_nascoste_solo_se_il_nome_e_nella_riga() -> None:
    assert DIPENDONO_DAI_NOMI == {"F401", "F841", "F811", "F821", "B007"}
    for regola in DIPENDONO_DAI_NOMI:
        assert not da_mostrare(voce(regola, 1, "os", None), {2}, RIGHE)
        assert da_mostrare(voce(regola, 1, "sys", None), {2}, RIGHE)
        # Senza il nome non si può sapere: meglio non mostrarla.
        assert not da_mostrare(voce(regola, 1, None, None), {2}, RIGHE)
    # Le altre regole non guardano i nomi.
    assert da_mostrare(voce("E711", 1, "os", None), {2}, RIGHE)


def test_il_nome_si_cerca_come_parola_intera_e_senza_i_punti() -> None:
    assert not da_mostrare(voce("F401", 1, "os.path", None), {2}, RIGHE)
    assert da_mostrare(voce("F401", 1, "o", None), {2}, RIGHE)
    assert da_mostrare(voce("F401", 1, "getcwd.x", None), {3}, RIGHE)
    # Caratteri speciali nel nome non rompono la ricerca.
    assert da_mostrare(voce("F401", 1, "getcwd(", None), {2}, RIGHE)


def test_il_nome_di_cui_parla_ruff() -> None:
    [f401] = consigli_di_stile("import os\n")
    assert f401._nome == "os"
    [f841] = consigli_di_stile("def f():\n    x = 1\n", "intermedio")
    assert f841._nome == "x"
    # Solo per le regole che guardano i nomi.
    [e711] = consigli_di_stile("x = 1\nif x == None:\n    pass\n")
    assert e711._nome is None
    # Il nome non finisce nella risposta.
    assert "_nome" not in f401.model_dump()


def test_import_usato_nella_riga_messa_da_parte_non_si_segnala() -> None:
    codice = "import os\nx = [1 2]  print(os.getcwd())\n"
    assert voci(codice) == [("errore", 2, "sintassi")]


def test_import_non_usato_si_segnala_anche_con_una_riga_messa_da_parte() -> None:
    codice = "import os, sys\nx = [1 2]  print(os.getcwd())\n"
    assert voci(codice) == [("errore", 2, "sintassi"), ("stile", 1, "F401")]


def test_nome_definito_nella_riga_messa_da_parte_non_e_inesistente() -> None:
    # `f` è definita nella riga 1, messa da parte: "nome che non esiste" sarebbe
    # falso.
    codice = "def f(a b):\n    return a\n\n\nf(1)\nprint(zzz)\n"
    assert voci(codice) == [("errore", 1, "sintassi"), ("si rompe", 6, "F821")]


def test_dopo_gli_errori_non_si_legge_solo_gli_errori() -> None:
    dati = client.post("/correggi", json={"codice": "x = foo(1,\n  2 3)\nimport os\n"})
    assert dati.json()["valido"] is False
    assert [v["regola"] for v in dati.json()["voci"]] == ["sintassi"]


def test_consigli_di_stile_ignora_gli_errori_di_sintassi_di_ruff() -> None:
    assert consigli_di_stile("x = [1 2]\nimport os\n") == []


def test_consigli_di_stile_con_risposte_strane_di_ruff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Ruff scrive sempre il nome tra apici inversi e non dà consigli su codice
    # con errori: qui si prova cosa succede se un giorno non fosse così.
    [vera] = chiedi_a_ruff("import os\n", ["F401"])
    sintassi = {**vera, "code": "invalid-syntax"}
    senza_nome = {**vera, "message": "import non usato"}
    due_nomi = {**vera, "message": "`a` imported but unused; consider `b`"}
    vuoto = {**vera, "message": "``c`"}
    monkeypatch.setattr(
        "app.consigli.chiedi_a_ruff",
        lambda codice, regole: [sintassi, senza_nome, due_nomi, vuoto],
    )
    nomi = [v._nome for v in consigli_di_stile("import os\n")]
    assert nomi == [None, "a", "c"]
