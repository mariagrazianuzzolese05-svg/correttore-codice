from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.correttore import ErroreSintassi, controlla_sintassi

app = FastAPI(title="correttore-codice")

MAX_CARATTERI = 20_000


class RichiestaCorrezione(BaseModel):
    codice: str = Field(min_length=1, max_length=MAX_CARATTERI)


class RispostaCorrezione(BaseModel):
    valido: bool
    errori: list[ErroreSintassi]


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/correggi",
    responses={
        400: {"description": "Il corpo della richiesta non è testo UTF-8 valido"}
    },
)
def correggi(richiesta: RichiestaCorrezione) -> RispostaCorrezione:
    errori = controlla_sintassi(richiesta.codice)
    return RispostaCorrezione(valido=not errori, errori=errori)
