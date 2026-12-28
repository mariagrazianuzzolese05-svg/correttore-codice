from typing import Any

from app.correzioni import (
    applica,
    correzione_di_ruff,
    inizi_delle_righe,
    senza_a_capo_finale,
    sulle_righe_scritte,
)
from app.voci import Correzione, Voce


def modifica(da: tuple[int, int], a: tuple[int, int], testo: str) -> dict[str, Any]:
    """Una modifica scritta come la scrive Ruff: (riga, colonna), da 1."""
    return {
        "content": testo,
        "location": {"row": da[0], "column": da[1]},
        "end_location": {"row": a[0], "column": a[1]},
    }


def fix(*modifiche: dict[str, Any], applicabilita: str = "safe") -> dict[str, Any]:
    return {"applicability": applicabilita, "edits": list(modifiche)}


def test_senza_correzione_niente() -> None:
    assert correzione_di_ruff("x = 1\n", [0, 6], None) is None


def test_display_only_non_si_applica() -> None:
    f = fix(modifica((1, 1), (1, 2), "y"), applicabilita="display-only")
    assert correzione_di_ruff("x = 1\n", [0, 6], f) is None


def test_unsafe_si_mostra_lo_stesso() -> None:
    f = fix(modifica((1, 1), (1, 2), "y"), applicabilita="unsafe")
    assert correzione_di_ruff("x = 1\n", [0, 6], f) == Correzione(
        da_riga=1, a_riga=1, prima="x = 1", dopo="y = 1"
    )


def test_cambia_un_pezzo_di_una_riga_in_mezzo() -> None:
    codice = "a = 1\nif x == None:\n    pass\n"
    f = fix(modifica((2, 4), (2, 13), "x is None"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=2, a_riga=2, prima="if x == None:", dopo="if x is None:"
    )


def test_togliere_una_riga_intera_tocca_solo_quella() -> None:
    # Ruff toglie "import os\n": finisce alla colonna 1 della riga dopo.
    codice = "import os\nimport re\n"
    f = fix(modifica((1, 1), (2, 1), ""))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=1, a_riga=1, prima="import os", dopo=""
    )


def test_togliere_l_ultima_riga() -> None:
    codice = "x = 1\nimport os\n"
    f = fix(modifica((2, 1), (3, 1), ""))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=2, a_riga=2, prima="import os", dopo=""
    )


def test_aggiungere_righe_prima_di_una_riga() -> None:
    # Solo un inserimento all'inizio della riga 2: la riga 2 resta, sopra le nuove.
    codice = "def f(x=None):\n    return x\n"
    f = fix(modifica((2, 1), (2, 1), "    x = x or []\n"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=2, a_riga=2, prima="    return x", dopo="    x = x or []\n    return x"
    )


def test_due_modifiche_su_righe_diverse_come_b006() -> None:
    codice = "def f(x=[]):\n    return x\n"
    f = fix(
        modifica((1, 9), (1, 11), "None"),
        modifica((2, 1), (2, 1), "    if x is None:\n        x = []\n"),
    )
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=1,
        a_riga=1,
        prima="def f(x=[]):",
        dopo="def f(x=None):\n    if x is None:\n        x = []",
    )


def test_modifica_su_piu_righe_come_sim102() -> None:
    codice = "if a:\n    if b:\n        print(1)\nz = 0\n"
    f = fix(modifica((1, 1), (3, 17), "if a and b:\n    print(1)"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=1,
        a_riga=3,
        prima="if a:\n    if b:\n        print(1)",
        dopo="if a and b:\n    print(1)",
    )


def test_modifica_che_finisce_alla_colonna_1_della_stessa_riga_dopo_un_altra() -> None:
    # La seconda modifica finisce alla colonna 1 della riga 3: la riga 3 non cambia.
    codice = "a\nb\nc\n"
    f = fix(modifica((1, 1), (1, 2), "A"), modifica((2, 1), (3, 1), ""))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=1, a_riga=2, prima="a\nb", dopo="A"
    )


def test_due_modifiche_sulla_stessa_riga_si_applicano_dalla_fine() -> None:
    # Se si applicasse prima quella a sinistra, la seconda finirebbe nel posto sbagliato.
    codice = "x = '{}'.format(a) + y\n"
    f = fix(modifica((1, 1), (1, 2), "valore"), modifica((1, 22), (1, 23), "zeta"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=1,
        a_riga=1,
        prima="x = '{}'.format(a) + y",
        dopo="valore = '{}'.format(a) + zeta",
    )


def test_ultima_riga_senza_a_capo() -> None:
    codice = "x = 1\nif x == None: pass"
    f = fix(modifica((2, 4), (2, 13), "x is None"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=2, a_riga=2, prima="if x == None: pass", dopo="if x is None: pass"
    )


def test_a_capo_di_windows() -> None:
    codice = "a = 1\r\nif x == None:\r\n    pass\r\n"
    f = fix(modifica((2, 4), (2, 13), "x is None"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=2, a_riga=2, prima="if x == None:", dopo="if x is None:"
    )


def test_le_colonne_sono_in_caratteri_non_in_byte() -> None:
    codice = 'è = "à"; y = x == None\n'
    f = fix(modifica((1, 14), (1, 23), "x is None"))
    assert correzione_di_ruff(codice, inizi_delle_righe(codice), f) == Correzione(
        da_riga=1,
        a_riga=1,
        prima='è = "à"; y = x == None',
        dopo='è = "à"; y = x is None',
    )


def test_inizi_delle_righe_con_tutti_gli_a_capo() -> None:
    assert inizi_delle_righe("a\nb\r\nc\rd") == [0, 2, 5, 7]
    # \f e \u2028 non sono "a capo" né per Ruff né per Python.
    assert inizi_delle_righe("a\fb\u2028c") == [0]


def test_senza_a_capo_finale_toglie_solo_l_ultimo() -> None:
    assert senza_a_capo_finale("a\n\n") == "a\n"
    assert senza_a_capo_finale("a\r\n") == "a"
    assert senza_a_capo_finale("a\r") == "a"
    assert senza_a_capo_finale("a\nb") == "a\nb"


def voce(riga: int, correzione: Correzione | None = None) -> Voce:
    return Voce(
        riga=riga,
        colonna=1,
        tipo="stile",
        regola="X",
        messaggio="m",
        messaggio_python=None,
        perche=None,
        testo_riga="",
        correzione=correzione,
        esempio=None,
        link="",
    )


def test_applica_cambia_solo_le_righe_della_correzione() -> None:
    codice = "a\nb\nc\nd\n"
    assert applica(codice, Correzione(da_riga=2, a_riga=3, prima="", dopo="X")) == (
        "a\nX\nd\n"
    )
    assert applica(codice, Correzione(da_riga=1, a_riga=1, prima="", dopo="X\nY")) == (
        "X\nY\nb\nc\nd\n"
    )
    # dopo vuoto = le righe si tolgono.
    assert applica(codice, Correzione(da_riga=4, a_riga=4, prima="", dopo="")) == (
        "a\nb\nc\n"
    )
    assert applica(
        "a\r\nb\r\n", Correzione(da_riga=1, a_riga=1, prima="", dopo="Z")
    ) == ("Z\nb\n")


def test_sulle_righe_scritte_cambia_solo_i_testi() -> None:
    righe = ["a", "b", "c", ""]
    corretta = voce(2, Correzione(da_riga=1, a_riga=2, prima="A\nB", dopo="Z"))
    assert sulle_righe_scritte(corretta, righe) == voce(
        2, Correzione(da_riga=1, a_riga=2, prima="a\nb", dopo="Z")
    ).model_copy(update={"testo_riga": "b"})
    senza = voce(3)
    assert sulle_righe_scritte(senza, righe) == senza.model_copy(
        update={"testo_riga": "c"}
    )
