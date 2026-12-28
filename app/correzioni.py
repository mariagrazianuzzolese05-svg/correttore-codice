import re
from typing import Any

from app.voci import Correzione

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
