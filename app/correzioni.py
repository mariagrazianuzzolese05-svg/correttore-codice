import re
from typing import Any, cast

from app.voci import Correzione, Voce

# Come Ruff, si va a capo con \n, \r\n o \r (non con gli altri caratteri che
# str.splitlines() conta come fine riga).
A_CAPO = re.compile(r"\r\n|\r|\n")
A_CAPO_FINALE = re.compile(r"(?:\r\n|\r|\n)\Z")


def inizi_delle_righe(codice: str) -> list[int]:
    """La posizione nel testo del primo carattere di ogni riga."""
    return [0] + [a_capo.end() for a_capo in A_CAPO.finditer(codice)]


def senza_a_capo_finale(testo: str) -> str:
    return A_CAPO_FINALE.sub("", testo)


def correzione_di_ruff(
    codice: str, inizi: list[int], fix: dict[str, Any] | None
) -> Correzione | None:
    """Applica la correzione di Ruff e restituisce solo le righe che cambiano.

    Ruff dice cosa sostituire con riga e colonna (in caratteri, da 1). La pagina
    cambia solo le righe da_riga..a_riga e lascia com'è tutto il resto.
    "display-only" = Ruff mostra un'idea ma dice che non va applicata da sola.
    `inizi` = inizi_delle_righe(codice), calcolati una volta per tutte le voci:
    così anche con migliaia di voci si lavora solo sulle righe che cambiano.
    """
    if fix is None or fix["applicability"] == "display-only":
        return None
    da_riga: int = min(e["location"]["row"] for e in fix["edits"])
    # Una modifica che finisce alla colonna 1 della riga dopo (es. toglie un'intera
    # riga con il suo "a capo") non tocca quella riga.
    a_riga: int = max(
        fine["row"] - 1
        if fine["column"] == 1 and fine["row"] > da_riga
        else fine["row"]
        for fine in (e["end_location"] for e in fix["edits"])
    )
    inizio_righe = inizi[da_riga - 1]
    fine_righe = [*inizi, len(codice)][a_riga]
    prima = codice[inizio_righe:fine_righe]

    def posizione(punto: dict[str, int]) -> int:
        """La posizione dentro `prima`, cioè contando dall'inizio di da_riga."""
        return inizi[punto["row"] - 1] + punto["column"] - 1 - inizio_righe

    modifiche = sorted(
        (
            (posizione(e["location"]), posizione(e["end_location"]), e["content"])
            for e in fix["edits"]
        ),
        reverse=True,
    )
    dopo = prima
    # Dalla fine all'inizio: così le posizioni delle modifiche prima restano giuste.
    for inizio, fine, testo in modifiche:
        dopo = dopo[:inizio] + testo + dopo[fine:]
    return Correzione(
        da_riga=da_riga,
        a_riga=a_riga,
        prima=senza_a_capo_finale(prima),
        dopo=senza_a_capo_finale(dopo),
    )


def applica(codice: str, correzione: Correzione) -> str:
    """Il codice con le righe da_riga..a_riga sostituite, come farà la pagina.

    Serve solo per controllare il resto del codice: il codice non viene eseguito.
    """
    righe = A_CAPO.split(codice)
    # dopo vuoto = le righe si tolgono (niente riga vuota al loro posto).
    nuove = [correzione.dopo] if correzione.dopo else []
    return "\n".join(
        [*righe[: correzione.da_riga - 1], *nuove, *righe[correzione.a_riga :]]
    )


def sulle_righe_scritte(voce: Voce, righe: list[str]) -> Voce:
    """La voce con il testo delle righe come le ha scritte l'utente (`righe`).

    Serve per le voci trovate sul codice con l'errore di sintassi già corretto:
    "Hai scritto" deve mostrare le righe dell'utente. Cambia solo il testo della
    riga corretta; la correzione resta quella calcolata sul codice corretto,
    quindi sistema anche l'errore di quella riga.
    """
    correzione = voce.correzione
    if correzione is not None:
        prima = "\n".join(righe[correzione.da_riga - 1 : correzione.a_riga])
        correzione = correzione.model_copy(update={"prima": prima})
    # I consigli e gli avvisi hanno sempre la riga: solo un errore può non averla.
    # cast non fa niente mentre il programma gira (serve a mypy): il mutante
    # cast(None, ...) è equivalente.
    riga = cast(int, voce.riga)  # pragma: no mutate
    return voce.model_copy(
        update={"testo_riga": righe[riga - 1], "correzione": correzione}
    )


# Regole che guardano i nomi in tutto il file: se una riga è messa da parte
# (sostituita da `pass`), un nome usato o definito lì sparisce, e queste regole
# potrebbero segnalare come sbagliato un codice giusto.
DIPENDONO_DAI_NOMI = frozenset({"F401", "F841", "F811", "F821", "B007"})


def da_mostrare(voce: Voce, messe_da_parte: set[int], righe: list[str]) -> bool:
    """Falso per le voci di cui non ci si può fidare per le righe messe da parte.

    `righe` sono le righe scritte. Una voce sulle righe messe da parte non si
    mostra. Una voce che parla di un nome (es. "import che non usi" per `os`) si
    nasconde solo se quel nome compare in una riga messa da parte: lì potrebbe
    essere usato, e finché la riga non si legge non si può sapere.
    """
    if voce.riga in messe_da_parte:
        return False
    correzione = voce.correzione
    if correzione is not None and any(
        correzione.da_riga <= riga <= correzione.a_riga for riga in messe_da_parte
    ):
        return False
    if voce.regola not in DIPENDONO_DAI_NOMI:
        return True
    # `os.path` si usa scrivendo `os`: basta cercare la prima parte del nome.
    nome = (voce._nome or "").split(".")[0]
    parola = re.compile(rf"\b{re.escape(nome)}\b")
    return bool(nome) and not any(parola.search(righe[r - 1]) for r in messe_da_parte)
