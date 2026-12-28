import json
import subprocess
import sys

from app.consigli import TEMPO_MASSIMO
from app.correzioni import A_CAPO
from app.voci import Voce

LINK = "https://docs.python.org/3/library/exceptions.html#SyntaxWarning"
MESSAGGIO = (
    "Python avvisa che questa riga può rompersi o fare una cosa diversa da quella "
    "che pensi: il messaggio di Python dice cosa ha visto."
)

# Gli avvisi di Python che Ruff segnala già con un consiglio in italiano.
# Per ognuno: la regola di Ruff e un pezzo del testo dell'avviso di Python.
COPERTI_DA_RUFF = {
    "W605": "invalid escape sequence",
    "F632": '"is',
    "F631": "assertion is always true",
    "B012": "in a 'finally' block",
    "RUF016": "indices must be integers or slices",
}

# Lo script gira in un processo a parte: lì si possono raccogliere TUTTI gli
# avvisi senza cambiare i filtri del server, che servono a più richieste insieme.
# Il nome "<codice>" non finisce nella risposta: serve solo a compile().
SCRIPT = """
import json, sys, warnings
with warnings.catch_warnings(record=True) as avvisi:
    warnings.simplefilter("always")
    compile(sys.stdin.read(), "<codice>", "exec")
print(json.dumps([[a.lineno, str(a.message)] for a in avvisi]))
"""


def avvisi_di_python(codice: str) -> list[Voce]:
    """Gli avvisi di Python sul codice (già valido), nel suo inglese, per riga.

    Python non dice la colonna di un avviso: si indica l'inizio della riga.
    """
    try:
        risultato = subprocess.run(
            [sys.executable, "-I", "-c", SCRIPT],
            input=codice,
            capture_output=True,
            text=True,
            timeout=TEMPO_MASSIMO,
            check=False,  # pragma: no mutate (mutante equivalente: None fa lo stesso)
        )
    except subprocess.TimeoutExpired:
        return []
    if risultato.returncode != 0:
        return []
    righe = A_CAPO.split(codice)
    return [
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
            link=LINK,
        )
        # Lo stesso avviso sulla stessa riga (es. `[1](2) + [1](2)`) una volta sola.
        for riga, testo in sorted({(r, t) for r, t in json.loads(risultato.stdout)})
    ]


def togli_doppioni(consigli: list[Voce], avvisi: list[Voce]) -> list[Voce]:
    """Toglie gli avvisi di Python che Ruff ha già spiegato sulla stessa riga."""
    gia_spiegati = {
        (c.riga, COPERTI_DA_RUFF[c.regola])
        for c in consigli
        if c.regola in COPERTI_DA_RUFF
    }
    return [
        a
        for a in avvisi
        if not any(
            riga == a.riga and pezzo in str(a.messaggio_python)
            for riga, pezzo in gia_spiegati
        )
    ]
