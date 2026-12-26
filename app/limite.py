import math
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

RICHIESTE_AL_MINUTO = 20
FINESTRA_SECONDI = 60
MAX_PERSONE_IN_MEMORIA = 10_000

# La frase per chi supera il limite, divisa per lingua come i consigli.
MESSAGGI: dict[str, str] = {
    "it": "Hai fatto troppe correzioni in poco tempo: riprova tra {secondi} secondi.",
}


class LimiteRichieste:
    """Conta le richieste di ogni persona nell'ultima finestra di tempo.

    Il conteggio sta nella memoria dell'app: riparte da zero a ogni riavvio e,
    con più copie dell'app, ognuna conta per conto suo. Va bene con una copia
    sola (v0.1); con più copie il conteggio andrà spostato su Redis.
    """

    def __init__(
        self,
        massimo: int,
        finestra: float,
        orologio: Callable[[], float] = time.monotonic,
        max_persone: int = MAX_PERSONE_IN_MEMORIA,
    ) -> None:
        self.massimo = massimo
        self.finestra = finestra
        self.orologio = orologio
        self.max_persone = max_persone
        self._richieste: dict[str, deque[float]] = defaultdict(deque)

    def attesa(self, chi: str) -> int:
        """0 se la richiesta può passare, altrimenti i secondi da aspettare."""
        adesso = self.orologio()
        if len(self._richieste) > self.max_persone:
            self._togli_inattivi(adesso)
        orari = self._richieste[chi]
        while orari and orari[0] <= adesso - self.finestra:
            orari.popleft()
        if len(orari) >= self.massimo:
            return math.ceil(orari[0] + self.finestra - adesso)
        orari.append(adesso)
        return 0

    def _togli_inattivi(self, adesso: float) -> None:
        """Toglie dalla memoria chi non ha fatto richieste nell'ultima finestra."""
        inattivi = [
            chi
            for chi, orari in self._richieste.items()
            if not orari or orari[-1] <= adesso - self.finestra
        ]
        for chi in inattivi:
            del self._richieste[chi]

    def azzera(self) -> None:
        self._richieste.clear()


def ip_del_cliente(request: Request) -> str:
    """L'indirizzo di chi fa la richiesta.

    Per ora è l'indirizzo che l'app vede direttamente. Dietro un proxy (Render,
    nginx) si cambia solo qui, dopo la prova con un X-Forwarded-For falso.
    """
    if request.client is None:
        return "sconosciuto"
    return request.client.host
