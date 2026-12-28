import subprocess
import warnings
from typing import Any

import pytest

from app.avvisi import (
    COPERTI_DA_RUFF,
    MESSAGGIO,
    avvisi_di_python,
    togli_doppioni,
)
from app.consigli import REGOLE
from app.voci import Voce
from tests.test_consigli import ESEMPI


def avvisi_veri(codice: str) -> list[tuple[int, str]]:
    """Gli avvisi che Python stesso dà su questo codice."""
    with warnings.catch_warnings(record=True) as avvisi:
        warnings.simplefilter("always")
        compile(codice, "<prova>", "exec")
    return sorted((a.lineno, str(a.message)) for a in avvisi)


def consiglio(riga: int, regola: str, messaggio_python: str | None = None) -> Voce:
    return Voce(
        riga=riga,
        colonna=1,
        tipo="si rompe",
        regola=regola,
        messaggio="m",
        messaggio_python=messaggio_python,
        perche=None,
        testo_riga="",
        correzione=None,
        esempio=None,
        link="",
    )


# Avvisi che nessuna regola di Ruff copre: arrivano nell'inglese di Python.
NON_COPERTI = "x = [1, 2](3)\ny = 1if x else 2\n"


def test_gli_avvisi_arrivano_come_li_dice_python() -> None:
    attesi = avvisi_veri(NON_COPERTI)
    assert len(attesi) == 2
    righe = NON_COPERTI.split("\n")
    assert avvisi_di_python(NON_COPERTI) == [
        Voce(
            riga=riga,
            colonna=1,
            tipo="si rompe",
            regola="python",
            messaggio=MESSAGGIO,
            messaggio_python=testo,
            perche=None,
            testo_riga=righe[riga - 1],
            correzione=None,
            esempio=None,
            link="https://docs.python.org/3/library/exceptions.html#SyntaxWarning",
        )
        for riga, testo in attesi
    ]


def test_gli_avvisi_sono_in_ordine_di_riga() -> None:
    # Python li dà fuori ordine: prima quelli letti, poi quelli trovati compilando.
    codice = "x = [1, 2](3)\ny = 1if x else 2\n"
    assert [a.riga for a in avvisi_di_python(codice)] == [1, 2]


def test_codice_senza_avvisi() -> None:
    assert avvisi_di_python("x = 1\n") == []


def test_tempo_massimo_5_secondi(monkeypatch: pytest.MonkeyPatch) -> None:
    visti: dict[str, Any] = {}

    def finto_run(comando: list[str], **opzioni: Any) -> Any:
        visti.update(opzioni)
        return subprocess.CompletedProcess(comando, 0, stdout="[]")

    monkeypatch.setattr(subprocess, "run", finto_run)
    avvisi_di_python("x = 1\n")
    assert visti["timeout"] == 5


def test_oltre_il_tempo_nessun_avviso(monkeypatch: pytest.MonkeyPatch) -> None:
    def finto_run(comando: list[str], **opzioni: Any) -> Any:
        raise subprocess.TimeoutExpired(comando, 5)

    monkeypatch.setattr(subprocess, "run", finto_run)
    assert avvisi_di_python(NON_COPERTI) == []


def test_se_il_processo_si_rompe_nessun_avviso(monkeypatch: pytest.MonkeyPatch) -> None:
    def finto_run(comando: list[str], **opzioni: Any) -> Any:
        return subprocess.CompletedProcess(comando, 1, stdout="")

    monkeypatch.setattr(subprocess, "run", finto_run)
    assert avvisi_di_python(NON_COPERTI) == []


@pytest.mark.parametrize("regola", sorted(COPERTI_DA_RUFF))
def test_ogni_regola_coperta_corrisponde_a_un_avviso_vero(regola: str) -> None:
    # Se Python cambia il testo di un avviso, questo test lo dice.
    codice = next(c for r, _, _, c in ESEMPI if r == regola)
    assert any(COPERTI_DA_RUFF[regola] in testo for _, testo in avvisi_veri(codice))
    # Le regole coperte si vedono già dal primo livello: il doppione sparisce sempre.
    assert REGOLE[regola][0] == "principiante"


def test_toglie_solo_l_avviso_spiegato_da_ruff_sulla_stessa_riga() -> None:
    consigli = [consiglio(1, "W605"), consiglio(2, "F401")]
    avvisi = [
        consiglio(1, "python", '"\\d" is an invalid escape sequence'),
        consiglio(1, "python", "'list' object is not callable"),
        consiglio(2, "python", '"\\d" is an invalid escape sequence'),
        consiglio(3, "python", '"\\d" is an invalid escape sequence'),
    ]
    assert togli_doppioni(consigli, avvisi) == avvisi[1:]


def test_il_processo_non_usa_file_della_cartella_corrente(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Con -I Python non carica moduli dalla cartella in cui gira il server.
    (tmp_path / "json.py").write_text("raise SystemExit(3)\n")
    monkeypatch.chdir(tmp_path)
    assert [a.regola for a in avvisi_di_python(NON_COPERTI)] == ["python", "python"]


def test_lo_stesso_avviso_sulla_stessa_riga_una_volta_sola() -> None:
    codice = "x = [1](2) + [1](2)\n"
    assert len(avvisi_veri(codice)) == 2
    assert len(avvisi_di_python(codice)) == 1
