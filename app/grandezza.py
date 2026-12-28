from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from fastapi import HTTPException

Messaggio = MutableMapping[str, Any]
Ricevi = Callable[[], Awaitable[Messaggio]]
Invia = Callable[[Messaggio], Awaitable[None]]
AppASGI = Callable[[MutableMapping[str, Any], Ricevi, Invia], Awaitable[None]]

# 100.000 caratteri sono circa 2.000 righe: ci sta un file intero di un esercizio.
MAX_CARATTERI = 100_000
# 100.000 caratteri possono pesare più di 100.000 byte: un'emoji scritta nel JSON
# come \ud83d\ude00 occupa 12 byte. 12 byte per carattere più 1 KB per il resto
# del JSON bastano per ogni richiesta valida e fermano quelle enormi prima di
# leggerle tutte.
MAX_BYTE = 12 * MAX_CARATTERI + 1024
MESSAGGIO = (
    "La richiesta è troppo grande: il codice può avere al massimo 100.000 caratteri."
)


class LimiteGrandezza:
    """Rifiuta con 413 le richieste più grandi di MAX_BYTE, senza leggerle tutte.

    FastAPI legge tutto il corpo prima di controllare i 100.000 caratteri: senza
    questo controllo un invio enorme finirebbe tutto in memoria. Il controllo sta
    nella lettura del corpo: quando l'app chiede il prossimo pezzo, se la
    richiesta è troppo grande risponde 413 invece di leggerlo.
    """

    def __init__(self, app: AppASGI, massimo: int = MAX_BYTE) -> None:
        self.app = app
        self.massimo = massimo

    async def __call__(
        self, scope: MutableMapping[str, Any], receive: Ricevi, send: Invia
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        dichiarata = dict(scope["headers"]).get(b"content-length")
        # Primo controllo: la grandezza che il client dichiara.
        troppo_grande = (
            dichiarata is not None
            and dichiarata.isdigit()
            and int(dichiarata) > self.massimo
        )
        letti = 0

        async def ricevi_contando() -> Messaggio:
            nonlocal letti
            if troppo_grande:
                raise HTTPException(status_code=413, detail=MESSAGGIO)
            messaggio = await receive()
            # Secondo controllo: i byte che arrivano davvero, pezzo per pezzo.
            letti += len(messaggio.get("body", b""))
            if letti > self.massimo:
                raise HTTPException(status_code=413, detail=MESSAGGIO)
            return messaggio

        await self.app(scope, ricevi_contando, send)
