import subprocess
from typing import Any

import pytest

from app import consigli
from app.consigli import (
    FRASI,
    REGOLE,
    TEMPO_MASSIMO,
    Livello,
    consigli_di_stile,
    regole_del_livello,
)
from app.correzioni import A_CAPO, inizi_delle_righe
from app.spiegazioni import ESEMPI as ESEMPI_NOSTRI
from app.spiegazioni import PERCHE
from app.voci import Correzione

# Un esempio di codice per ogni regola: (regola, livello, tipo, codice).
ESEMPI: list[tuple[str, Livello, str, str]] = [
    ("F401", "principiante", "stile", "import os\n"),
    ("F841", "principiante", "stile", "def f():\n    x = 1\n"),
    ("E711", "principiante", "stile", "def f(x):\n    return x == None\n"),
    ("E712", "principiante", "stile", "def f(x):\n    return x == True\n"),
    ("E722", "principiante", "stile", "try:\n    pass\nexcept:\n    pass\n"),
    ("E741", "principiante", "stile", "l = 1\n"),
    (
        "F811",
        "principiante",
        "si rompe",
        "def f():\n    return 1\n\n\ndef f():\n    return 2\n",
    ),
    ("B006", "principiante", "si rompe", "def f(x=[]):\n    return x\n"),
    (
        "N805",
        "principiante",
        "si rompe",
        "class A:\n    def add(prodotto):\n        return prodotto\n",
    ),
    ("F821", "principiante", "si rompe", "def f():\n    return prodotti\n"),
    ("W605", "principiante", "si rompe", 'x = "\\d"\n'),
    ("F632", "principiante", "si rompe", "def f(x):\n    return x is 1\n"),
    ("F631", "principiante", "si rompe", 'def f(x):\n    assert (x, "m")\n'),
    (
        "B012",
        "principiante",
        "si rompe",
        "def f():\n    try:\n        pass\n    finally:\n        return 1\n",
    ),
    ("RUF016", "principiante", "si rompe", "x = (1, 2)[0, 1]\n"),
    ("B007", "intermedio", "stile", "for i in range(3):\n    print(1)\n"),
    ("SIM118", "intermedio", "stile", "def f(k, d):\n    return k in d.keys()\n"),
    (
        "SIM102",
        "intermedio",
        "stile",
        "def f(a, b):\n    if a:\n        if b:\n            print(1)\n",
    ),
    (
        "RET505",
        "intermedio",
        "stile",
        "def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n",
    ),
    ("C416", "intermedio", "stile", "def f(xs):\n    return [x for x in xs]\n"),
    ("N802", "intermedio", "stile", "def Somma():\n    return 1\n"),
    ("N806", "intermedio", "stile", "def f():\n    Totale = 1\n    return Totale\n"),
    (
        "SIM110",
        "avanzato",
        "stile",
        (
            "def f(xs):\n    for x in xs:\n        if x:\n            return True\n"
            "    return False\n"
        ),
    ),
    (
        "SIM108",
        "avanzato",
        "stile",
        "def f(a):\n    if a:\n        b = 1\n    else:\n        b = 2\n    return b\n",
    ),
    ("UP032", "avanzato", "stile", "def f(n):\n    return 'Ciao {}'.format(n)\n"),
    ("PLR2004", "avanzato", "stile", "def f(x):\n    return x > 42\n"),
    (
        "BLE001",
        "avanzato",
        "stile",
        "def f():\n    try:\n        pass\n    except Exception:\n        pass\n",
    ),
    (
        "B904",
        "avanzato",
        "stile",
        (
            "def f(d):\n    try:\n        return d[1]\n    except KeyError:\n"
            "        raise ValueError('manca')\n"
        ),
    ),
    (
        "C901",
        "avanzato",
        "stile",
        "def f(x):\n"
        + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(11)),
    ),
]


@pytest.mark.parametrize(("regola", "livello", "tipo", "codice"), ESEMPI)
def test_ogni_regola_si_vede_dal_suo_livello(
    regola: str, livello: Livello, tipo: str, codice: str
) -> None:
    consigli = {c.regola: c for c in consigli_di_stile(codice, livello)}
    assert regola in consigli
    assert consigli[regola].tipo == tipo
    assert consigli[regola].messaggio == FRASI["it"][regola]


@pytest.mark.parametrize(
    ("regola", "livello", "codice"),
    [(r, liv, c) for r, liv, _, c in ESEMPI if liv != "principiante"],
)
def test_le_regole_avanzate_non_si_vedono_al_livello_sotto(
    regola: str, livello: Livello, codice: str
) -> None:
    sotto: Livello = "principiante" if livello == "intermedio" else "intermedio"
    assert regola not in {c.regola for c in consigli_di_stile(codice, sotto)}


def test_ogni_regola_ha_un_esempio_e_una_frase() -> None:
    assert {r for r, *_ in ESEMPI} == set(REGOLE) == set(FRASI["it"])


def test_ogni_regola_ha_il_perche_e_un_esempio_nostro() -> None:
    assert set(PERCHE["it"]) == set(ESEMPI_NOSTRI["it"]) == set(REGOLE)
    for prima, dopo in ESEMPI_NOSTRI["it"].values():
        assert prima != dopo


# Le regole che negli esempi qui sopra Ruff sa correggere da solo.
CORRETTE_DA_RUFF = {
    "F401", "F841", "E711", "E712", "B006", "N805", "W605", "F632",
    "B007", "SIM118", "SIM102", "RET505", "C416", "SIM110", "SIM108", "UP032",
}  # fmt: skip


def applica(codice: str, correzione: Correzione) -> str:
    """Fa quello che farà la pagina: cambia solo le righe da_riga..a_riga."""
    righe = A_CAPO.split(codice)
    nuove = correzione.dopo.split("\n") if correzione.dopo else []
    return "\n".join(
        righe[: correzione.da_riga - 1] + nuove + righe[correzione.a_riga :]
    )


@pytest.mark.parametrize(("regola", "livello", "tipo", "codice"), ESEMPI)
def test_correzione_di_ruff_oppure_esempio_nostro(
    regola: str, livello: Livello, tipo: str, codice: str
) -> None:
    voce = next(v for v in consigli_di_stile(codice, "avanzato") if v.regola == regola)
    assert voce.perche == PERCHE["it"][regola]
    if regola in CORRETTE_DA_RUFF:
        assert voce.esempio is None
        assert voce.correzione is not None
        corretto = applica(codice, voce.correzione)
        compile(corretto, "<codice>", "exec")
        assert regola not in {v.regola for v in consigli_di_stile(corretto, "avanzato")}
    else:
        assert voce.correzione is None
        assert voce.esempio is not None
        assert (voce.esempio.prima, voce.esempio.dopo) == ESEMPI_NOSTRI["it"][regola]


def test_regole_del_livello_si_sommano() -> None:
    assert len(regole_del_livello("principiante")) == 15
    assert len(regole_del_livello("intermedio")) == 22
    assert len(regole_del_livello("avanzato")) == 29


def test_consiglio_completo_con_riga_colonna_e_link() -> None:
    consigli = consigli_di_stile("x = 1\nimport os\n")
    assert [c.model_dump() for c in consigli] == [
        {
            "riga": 2,
            "colonna": 8,
            "tipo": "stile",
            "regola": "F401",
            "messaggio": FRASI["it"]["F401"],
            "messaggio_python": None,
            "perche": PERCHE["it"]["F401"],
            "testo_riga": "import os",
            "correzione": {
                "da_riga": 2,
                "a_riga": 2,
                "prima": "import os",
                "dopo": "",
            },
            "esempio": None,
            "link": "https://docs.astral.sh/ruff/rules/unused-import",
        }
    ]


def test_consiglio_con_esempio_e_testo_della_riga() -> None:
    consigli = consigli_di_stile("x = 1\nl = 2\ny = 3\n")
    assert [c.model_dump() for c in consigli] == [
        {
            "riga": 2,
            "colonna": 1,
            "tipo": "stile",
            "regola": "E741",
            "messaggio": FRASI["it"]["E741"],
            "messaggio_python": None,
            "perche": PERCHE["it"]["E741"],
            "testo_riga": "l = 2",
            "correzione": None,
            "esempio": {"prima": "l = [3, 5]", "dopo": "voti = [3, 5]"},
            "link": "https://docs.astral.sh/ruff/rules/ambiguous-variable-name",
        }
    ]


def test_codice_pulito_nessun_consiglio() -> None:
    assert consigli_di_stile("def somma(a, b):\n    return a + b\n") == []


def test_ruff_non_esegue_il_codice(tmp_path: Any) -> None:
    file_spia = tmp_path / "spia.txt"
    codice = f"open({str(file_spia)!r}, 'w').write('eseguito!')\n"
    consigli_di_stile(codice, "avanzato")
    assert not file_spia.exists()


def test_ruff_ignora_i_file_di_configurazione(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "ruff.toml").write_text("[lint.mccabe]\nmax-complexity = 1\n")
    monkeypatch.chdir(tmp_path)
    codice = "def f(x):\n    if x:\n        return 1\n    return 2\n"
    assert consigli_di_stile(codice, "avanzato") == []


def test_tempo_massimo_5_secondi(monkeypatch: pytest.MonkeyPatch) -> None:
    visti: dict[str, Any] = {}

    def finto_run(comando: list[str], **opzioni: Any) -> Any:
        visti.update(opzioni)
        return subprocess.CompletedProcess(comando, 0, stdout="[]")

    monkeypatch.setattr(subprocess, "run", finto_run)
    consigli_di_stile("x = 1\n")
    assert TEMPO_MASSIMO == 5
    assert visti["timeout"] == 5


def test_se_ruff_va_oltre_il_tempo_nessun_consiglio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def finto_run(comando: list[str], **opzioni: Any) -> Any:
        raise subprocess.TimeoutExpired(comando, 5)

    monkeypatch.setattr(subprocess, "run", finto_run)
    assert consigli_di_stile("import os\n") == []


def test_se_ruff_si_rompe_nessun_consiglio(monkeypatch: pytest.MonkeyPatch) -> None:
    def finto_run(comando: list[str], **opzioni: Any) -> Any:
        return subprocess.CompletedProcess(comando, 2, stdout="")

    monkeypatch.setattr(subprocess, "run", finto_run)
    assert consigli_di_stile("import os\n") == []


def test_le_righe_si_contano_una_volta_sola_per_tutte_le_voci(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Con 10.000 voci, ricontare le righe di 100.000 caratteri per ogni voce
    # porta la correzione da 1 a 20 secondi. Il test conta le chiamate, non il
    # tempo: così non dipende da quanto è veloce il computer.
    chiamate = []

    def conta(codice: str) -> list[int]:
        chiamate.append(codice)
        return inizi_delle_righe(codice)

    monkeypatch.setattr(consigli, "inizi_delle_righe", conta)
    voci = consigli_di_stile("import os\nimport re\nimport sys\n")
    assert len(voci) == 3
    assert len(chiamate) == 1
