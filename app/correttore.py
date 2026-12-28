import re
import warnings
from dataclasses import dataclass, field

from app.consigli import righe_sbagliate_per_ruff
from app.correzioni import A_CAPO
from app.sintassi import (
    CORREZIONI,
    NOME_FILE,
    NON_SI_COMPILA,
    SPIEGAZIONI,
    correzione_sicura,
    e_un_errore_vero,
    esempio,
    quale_errore,
    rientro,
)
from app.voci import Voce

LINK = "https://docs.python.org/3/library/exceptions.html#SyntaxError"
NON_SI_LEGGE = (
    "Python non riesce a leggere il codice a questa riga, quindi il programma "
    "non parte: il messaggio di Python dice cosa si aspettava."
)
TROPPO_COMPLESSO = "Codice troppo complesso o non leggibile"

# compile() avvisa con SyntaxWarning per alcune cose che funzionano ancora ma sono
# sbagliate (es. "\d" in una stringa, `x is 1`). Qui gli avvisi si ignorano: li
# raccoglie app/avvisi.py in un processo a parte. Il filtro si imposta una volta
# sola qui, non dentro la funzione, perché cambiare i filtri mentre più richieste
# girano insieme nei thread non è sicuro.
warnings.filterwarnings("ignore", category=SyntaxWarning, module=NOME_FILE)


# Oltre questo numero di errori di sintassi ci si ferma: il codice va sistemato
# prima, e ogni errore costa due compilazioni.
MAX_ERRORI = 20
# Trova sempre qualcosa, anche una parola vuota: `while(x y):` dà "while".
PRIMA_PAROLA = re.compile(r"\s*(\w*)")


@dataclass
class Controllo:
    """Il risultato del controllo della sintassi."""

    errori: list[Voce]
    # Il codice con gli errori corretti o messi da parte, che Python sa leggere:
    # su questo si chiedono i consigli. None = dopo gli errori non si legge.
    codice_letto: str | None
    # Le righe con un errore senza correzione sicura, sostituite da un
    # segnaposto. Servono solo quando il codice si legge.
    messe_da_parte: set[int] = field(default_factory=set)


def controlla_sintassi(codice: str) -> list[Voce]:
    return controlla_tutto(codice).errori


def controlla_tutto(codice: str) -> Controllo:
    """Tutti gli errori di sintassi, come fa Python prima di eseguire, SENZA eseguire.

    compile() trova anche gli errori che ast.parse non vede (es. `return` fuori
    da una funzione) ma si ferma al primo. Allora, su una copia del codice, la
    riga sbagliata si corregge (se c'è una correzione sicura) o si mette da parte
    con `pass`, e si ricompila per trovare l'errore dopo. Un errore trovato così
    si accetta solo se è vero (vedi e_un_errore_vero), non una conseguenza.
    """
    lavoro = A_CAPO.split(codice)
    errori: list[Voce] = []
    messe_da_parte: set[int] = set()
    # Si calcola al primo errore: prima non serve.
    righe_ruff: frozenset[int]
    for _ in range(MAX_ERRORI):
        testo = "\n".join(lavoro)
        try:
            compile(testo, NOME_FILE, "exec")
        except SyntaxError as errore:
            riga = errore.lineno
            if riga is None:
                # Es. un carattere nullo nel codice: Python non dice la riga, quindi
                # non si può né correggere né mettere da parte. Ci si ferma qui.
                errori.append(voce_dell_errore(testo, errore))
                return Controllo(errori, None)
            if not errori:
                righe_ruff = righe_sbagliate_per_ruff(codice)
            elif riga in cambiate(errori) or not e_un_errore_vero(
                testo, errore, righe_ruff
            ):
                return Controllo(errori, None)
            voce = voce_dell_errore(testo, errore, righe_ruff)
            errori.append(voce)
            if voce.correzione is None:
                lavoro[riga - 1] = segnaposto(lavoro, riga)
                messe_da_parte.add(riga)
            else:
                lavoro[riga - 1] = voce.correzione.dopo
        except NON_SI_COMPILA:
            if errori:
                return Controllo(errori, None)
            return Controllo([troppo_complesso()], None)
        else:
            return Controllo(errori, testo, messe_da_parte)
    return Controllo(errori, None)


def segnaposto(righe: list[str], riga: int) -> str:
    """La riga che prende il posto di una riga messa da parte.

    `pass` se la riga è da sola. Se apre un blocco (finisce con i due punti, o
    la riga dopo è più a destra) serve un blocco dello stesso tipo, così le righe
    dentro non diventano errori finti: `return` resta in una funzione, `break` in
    un ciclo, `await` in una funzione async.
    """
    testo = righe[riga - 1]
    rientro_dopo = next((len(rientro(r)) for r in righe[riga:] if r.strip()), 0)
    if not testo.rstrip().endswith(":") and rientro_dopo <= len(rientro(testo)):
        return rientro(testo) + "pass"
    parola = PRIMA_PAROLA.match(testo)[1]  # type: ignore[index]
    blocchi = {
        "def": f"def _riga_{riga}():",
        "async": f"async def _riga_{riga}():",
        "class": f"class _Riga{riga}:",
        "for": "while True:",
        "while": "while True:",
    }
    return rientro(testo) + blocchi.get(parola, "if True:")


def cambiate(errori: list[Voce]) -> set[int | None]:
    return {e.riga for e in errori}


def troppo_complesso() -> Voce:
    return Voce(
        riga=None,
        colonna=None,
        tipo="errore",
        regola="sintassi",
        messaggio=TROPPO_COMPLESSO,
        messaggio_python=None,
        perche=None,
        testo_riga="",
        correzione=None,
        esempio=None,
        link=LINK,
    )


def voce_dell_errore(
    codice: str, errore: SyntaxError, righe_ruff: frozenset[int] = frozenset()
) -> Voce:
    """L'errore di Python come voce: in italiano se è uno di quelli che conosciamo."""
    righe = A_CAPO.split(codice)
    riga = errore.lineno or 0
    # Per alcuni errori (es. `return` fuori da una funzione) Python non dà il testo
    # della riga: lo prendiamo dal codice.
    testo = righe[riga - 1] if 0 < riga <= len(righe) else ""
    nome = quale_errore(errore.msg)
    if nome is None:
        return Voce(
            riga=errore.lineno,
            colonna=errore.offset,
            tipo="errore",
            regola="sintassi",
            messaggio=NON_SI_LEGGE,
            messaggio_python=errore.msg,
            perche=None,
            testo_riga=testo,
            correzione=None,
            esempio=None,
            link=LINK,
        )
    correttore = CORREZIONI.get(nome)
    if correttore is None or errore.offset is None:
        nuova = None
    else:
        nuova = correttore(righe, riga, errore.offset, errore.msg)
    correzione = correzione_sicura(righe, riga, nuova, righe_ruff)
    spiegazione = SPIEGAZIONI[nome]
    return Voce(
        riga=errore.lineno,
        colonna=errore.offset,
        tipo="errore",
        regola="sintassi",
        messaggio=spiegazione.messaggio,
        messaggio_python=errore.msg,
        perche=spiegazione.perche,
        testo_riga=testo,
        correzione=correzione,
        # L'esempio serve solo quando non c'è una correzione sicura della riga.
        esempio=None if correzione else esempio(nome),
        link=LINK,
    )
