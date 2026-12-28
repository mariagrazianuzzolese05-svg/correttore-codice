from pathlib import Path

import pytest

from app.correttore import LINK, NON_SI_LEGGE, controlla_sintassi, voce_dell_errore
from app.sintassi import (
    CORREZIONI,
    NOME_FILE,
    SPIEGAZIONI,
    allinea_alla_riga_sopra,
    chiudi_a_fine_riga,
    chiudi_la_parentesi,
    chiudi_le_virgolette,
    correzione_sicura,
    metti_doppio_uguale,
    metti_le_parentesi_a_print,
    quale_errore,
    sposta_nel_blocco,
    tab_in_spazi,
)
from app.voci import Correzione, Esempio

# Un codice sbagliato per ognuno dei 16 errori: (nome, codice).
CASI = [
    ("due punti", "def f()\n    return 1\n"),
    ("print", "print 'ciao'\n"),
    ("uguale", "if x = 1:\n    pass\n"),
    ("parentesi aperta", "x = (1 + 2\n"),
    ("parentesi chiusa", "x = 1 + 2)\n"),
    ("virgolette", "x = 'ciao\n"),
    ("virgolette triple", 'x = """ciao\n'),
    ("virgola", "x = [1 2]\n"),
    ("blocco vuoto", "if x:\nprint(1)\n"),
    ("rientro inatteso", "x = 1\n    y = 2\n"),
    ("rientro a metà", "if x:\n        a = 1\n    b = 2\n"),
    ("tab e spazi", "if x:\n    a = 1\n\tb = 2\n"),
    ("return fuori", "return 5\n"),
    ("break fuori", "break\n"),
    ("elif dopo else", "if x:\n    pass\nelse:\n    pass\nelif y:\n    pass\n"),
    ("assegnare a una chiamata", "f() = 3\n"),
]


def messaggio_di_python(codice: str) -> str:
    with pytest.raises(SyntaxError) as errore:
        compile(codice, "<prova>", "exec", dont_inherit=True)
    return errore.value.msg


def test_sono_16_errori_e_9_hanno_una_correzione() -> None:
    assert len(SPIEGAZIONI) == 16
    assert {nome for nome, _ in CASI} == set(SPIEGAZIONI)
    assert len(CORREZIONI) == 9
    assert set(CORREZIONI) <= set(SPIEGAZIONI)


@pytest.mark.parametrize(("nome", "codice"), CASI)
def test_il_messaggio_vero_di_python_si_riconosce(nome: str, codice: str) -> None:
    # Se Python cambia il testo di un messaggio, questo test lo dice.
    assert quale_errore(messaggio_di_python(codice)) == nome


@pytest.mark.parametrize(("nome", "codice"), CASI)
def test_la_voce_ha_frase_perche_e_correzione_o_esempio(nome: str, codice: str) -> None:
    [voce] = controlla_sintassi(codice)
    spiegazione = SPIEGAZIONI[nome]
    assert voce.messaggio == spiegazione.messaggio
    assert voce.perche == spiegazione.perche
    assert voce.messaggio_python == messaggio_di_python(codice)
    if nome in CORREZIONI:
        assert voce.correzione is not None
        assert voce.esempio is None
    else:
        assert voce.correzione is None
        assert voce.esempio == Esempio(
            prima=spiegazione.esempio[0], dopo=spiegazione.esempio[1]
        )


# (codice, riga che diventa) per le 9 correzioni, anche nei casi meno semplici.
CORRETTI = [
    ("def f()\n    return 1\n", "def f():"),
    ("for i in range(3)\n    print(i)\n", "for i in range(3):"),
    ("if x == 1  # commento\n    pass\n", "if x == 1:  # commento"),
    ("print 'ciao'\n", "print('ciao')"),
    ("if x:\n    print x, y\n", "    print(x, y)"),
    ("if x = 1:\n    pass\n", "if x == 1:"),
    ("x = (1 + 2\n", "x = (1 + 2)"),
    ("x = [1, 2\n", "x = [1, 2]"),
    ("if (x > 1:\n    pass\n", None),  # "invalid syntax": nessuna spiegazione
    ("x = 1 + 2)\n", "x = 1 + 2"),
    ("x = 'ciao\n", "x = 'ciao'"),
    ('x = f"ciao {n}\n', 'x = f"ciao {n}"'),
    ("if x:\nprint(1)\n", "    print(1)"),
    ("def f():\n    if x:\n    return 1\n", "        return 1"),
    ("x = 1\n    y = 2\n", "y = 2"),
    ("if x:\n    a = 1\n        b = 2\n", "    b = 2"),
    ("if x:\n    a = 1\n    # nota\n        b = 2\n", "    b = 2"),
    ("if x:\n    a = 1\n\tb = 2\n", "    b = 2"),
    ("if x:\r\n    a = 1\r\n\tb = 2\r\n", "    b = 2"),
]


@pytest.mark.parametrize(("codice", "dopo"), CORRETTI)
def test_correzione_della_riga(codice: str, dopo: str | None) -> None:
    [voce] = controlla_sintassi(codice)
    if dopo is None:
        assert voce.correzione is None
        return
    assert voce.correzione is not None
    assert voce.correzione.dopo == dopo
    assert voce.correzione.prima == voce.testo_riga
    assert voce.correzione.da_riga == voce.correzione.a_riga == voce.riga


# Correzioni che non bastano: Python troverebbe ancora un errore. Si mostra l'esempio.
NON_SICURE = [
    "    print x, y\n",  # tolto il rientro, `print x, y` è ancora sbagliato
    "def f():\n",  # il blocco manca alla fine del file: niente da spostare
    "if x:\n\n",  # la riga dopo i due punti è vuota
    "if x:\n\ta = 1\n        b = 2\n",  # il tab è nella riga sopra, non in questa
    "x = 'ciao  # commento\n",  # con un commento non si sa dove chiudere
    "print('ciao)\n",  # chiudere a fine riga non basta
]


@pytest.mark.parametrize("codice", NON_SICURE)
def test_correzione_non_sicura_diventa_esempio(codice: str) -> None:
    [voce] = controlla_sintassi(codice)
    assert voce.perche is not None
    assert voce.correzione is None
    assert voce.esempio is not None


def test_errore_che_non_conosciamo_resta_con_il_messaggio_di_python() -> None:
    [voce] = controlla_sintassi("x = 1 +\n")
    assert voce.model_dump() == {
        "riga": 1,
        "colonna": 8,
        "tipo": "errore",
        "regola": "sintassi",
        "messaggio": NON_SI_LEGGE,
        "messaggio_python": "invalid syntax",
        "perche": None,
        "testo_riga": "x = 1 +",
        "correzione": None,
        "esempio": None,
        "link": LINK,
    }


def test_voce_completa_con_correzione() -> None:
    [voce] = controlla_sintassi("x = 1\nif x = 1:\n    pass\n")
    spiegazione = SPIEGAZIONI["uguale"]
    assert voce.model_dump() == {
        "riga": 2,
        "colonna": 4,
        "tipo": "errore",
        "regola": "sintassi",
        "messaggio": spiegazione.messaggio,
        "messaggio_python": (
            "invalid syntax. Maybe you meant '==' or ':=' instead of '='?"
        ),
        "perche": spiegazione.perche,
        "testo_riga": "if x = 1:",
        "correzione": {
            "da_riga": 2,
            "a_riga": 2,
            "prima": "if x = 1:",
            "dopo": "if x == 1:",
        },
        "esempio": None,
        "link": LINK,
    }


def test_il_testo_della_riga_viene_dal_codice_anche_quando_python_non_lo_da() -> None:
    errore = SyntaxError("'return' outside function", ("<codice>", 2, 1, None))
    assert errore.text is None
    voce = voce_dell_errore("x = 1\nreturn 5\n", errore)
    assert voce.testo_riga == "return 5"


@pytest.mark.parametrize(
    ("riga", "testo"), [(None, ""), (0, ""), (1, "x = 1"), (2, "y"), (3, "")]
)
def test_testo_solo_per_le_righe_che_esistono(riga: int | None, testo: str) -> None:
    errore = SyntaxError("invalid syntax", ("<codice>", riga, 1, None))
    voce = voce_dell_errore("x = 1\ny", errore)
    assert voce.testo_riga == testo
    assert voce.riga == riga


def test_senza_colonna_niente_correzione_ma_l_esempio() -> None:
    errore = SyntaxError("expected ':'", ("<codice>", 1, None, None))
    voce = voce_dell_errore("def f()\n    pass\n", errore)
    assert voce.correzione is None
    assert voce.esempio is not None


def test_il_messaggio_deve_combaciare_tutto() -> None:
    assert quale_errore("unexpected indent") == "rientro inatteso"
    assert quale_errore("unexpected indent!") is None
    assert quale_errore("an unexpected indent") is None
    assert quale_errore("expected ':'") == "due punti"
    assert quale_errore("expected ';'") is None


def test_chiudi_a_fine_riga() -> None:
    assert chiudi_a_fine_riga("x = (1  ", ")") == "x = (1)"
    assert chiudi_a_fine_riga("if (x > 1:", ")") == "if (x > 1):"
    assert chiudi_a_fine_riga("x = (1  # nota", ")") is None


def test_print_che_non_si_riconosce() -> None:
    assert metti_le_parentesi_a_print(["print"], 1, 1, "") is None
    assert metti_le_parentesi_a_print(["print x  # nota"], 1, 1, "") is None
    assert metti_le_parentesi_a_print(["  print x  "], 1, 1, "") == "  print(x)"
    assert metti_le_parentesi_a_print(["printx"], 1, 1, "") is None


def test_uguale_che_non_c_e() -> None:
    assert metti_doppio_uguale(["if x == 1:"], 1, 1, "") == "if x === 1:"
    assert metti_doppio_uguale(["if x"], 1, 1, "") is None
    # Cerca l'uguale dalla colonna dell'errore, non dall'inizio della riga.
    assert metti_doppio_uguale(["y = 2 if x = 1"], 1, 10, "") == "y = 2 if x == 1"
    # Il primo uguale dopo la colonna, anche se ce ne sono altri più avanti.
    assert metti_doppio_uguale(["if x = 1 and y = 2"], 1, 4, "") == (
        "if x == 1 and y = 2"
    )
    assert metti_doppio_uguale(["x=1"], 1, 2, "") == "x==1"
    assert metti_doppio_uguale(["=1"], 1, 1, "") == "==1"


def test_parentesi_e_virgolette_che_non_ci_sono() -> None:
    assert chiudi_la_parentesi(["x = 1"], 1, 1, "") is None
    assert chiudi_la_parentesi(["x = [1"], 1, 5, "") == "x = [1]"
    assert chiudi_la_parentesi(["x = {1"], 1, 5, "") == "x = {1}"
    assert chiudi_le_virgolette(["x = 1"], 1, 1, "") is None
    assert chiudi_le_virgolette(['x = "a'], 1, 1, "") == 'x = "a"'
    assert chiudi_le_virgolette(["X = 'a"], 1, 1, "") == "X = 'a'"


def test_blocco_con_messaggio_strano() -> None:
    assert sposta_nel_blocco(["if x:", "y"], 2, 1, "expected an indented block") is None
    assert sposta_nel_blocco(["  if x:", "y"], 2, 1, "on line 1") == "      y"
    righe = ["x = 1"] * 11 + ["  if x:", "y"]
    assert sposta_nel_blocco(righe, 13, 1, "after 'if' statement on line 12") == (
        "      y"
    )


def test_allinea_senza_righe_sopra() -> None:
    assert allinea_alla_riga_sopra(["  x = 1"], 1, 1, "") == "x = 1"
    assert allinea_alla_riga_sopra(["", "  # nota", "  x"], 3, 1, "") == "x"


def test_tab_solo_nel_rientro() -> None:
    assert tab_in_spazi(["\t\tx = '\t'"], 1, 1, "") == "        x = '\t'"


def test_correzione_sicura() -> None:
    righe = ["if x:", "print(1)", ""]
    assert correzione_sicura(righe, 2, None, frozenset()) is None
    assert correzione_sicura(righe, 2, "print(1)", frozenset()) is None
    # Una riga che Python non riesce nemmeno a leggere (troppo annidata).
    assert correzione_sicura(righe, 2, "    " + "-" * 19_999 + "1", frozenset()) is None
    assert correzione_sicura(righe, 2, "    print(1)", frozenset()) == Correzione(
        da_riga=2, a_riga=2, prima="print(1)", dopo="    print(1)"
    )


def test_la_correzione_non_esegue_il_codice(tmp_path: Path) -> None:
    # Il controllo della correzione compila soltanto: niente viene eseguito.
    spia = tmp_path / "spia.txt"
    codice = f"def f()\n    pass\nopen({str(spia)!r}, 'w').write('eseguito!')\n"
    [voce] = controlla_sintassi(codice)
    assert voce.correzione is not None
    assert not spia.exists()


def test_correzione_sicura_con_un_altro_errore_vero_dopo() -> None:
    # Riga 1 corretta; la riga 3 ha un errore vero (Ruff lo vede): va bene.
    righe = ["if x", "    pass", "y = [1 2]"]
    assert correzione_sicura(righe, 1, "if x:", frozenset({1, 3})) == Correzione(
        da_riga=1, a_riga=1, prima="if x", dopo="if x:"
    )
    # Lo stesso errore, se Ruff non lo vede, potrebbe nascere dalla riga nuova.
    assert correzione_sicura(righe, 1, "if x:", frozenset({1})) is None
    # Un errore sulla riga corretta o prima non va mai bene.
    assert (
        correzione_sicura(["y = [1 2]", "if x"], 2, "if x:", frozenset({1, 2})) is None
    )


def test_si_ignorano_solo_gli_avvisi_del_codice_controllato() -> None:
    # Il filtro in app/correttore.py vale solo per il codice dell'utente: gli
    # avvisi di altri file restano (e in pytest diventano errori).
    with pytest.warns(SyntaxWarning):
        compile("x = '\\d'", "altro.py", "exec")
    compile("x = '\\d'", NOME_FILE, "exec")
