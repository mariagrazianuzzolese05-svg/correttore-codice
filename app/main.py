from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.consigli import Consiglio, Livello, consigli_di_stile
from app.correttore import ErroreSintassi, controlla_sintassi

app = FastAPI(title="correttore-codice")

MAX_CARATTERI = 20_000


class RichiestaCorrezione(BaseModel):
    codice: str = Field(min_length=1, max_length=MAX_CARATTERI)
    livello: Livello = "principiante"


class RispostaCorrezione(BaseModel):
    valido: bool = Field(
        description="true se la sintassi è giusta; i consigli possono esserci lo stesso"
    )
    errori: list[ErroreSintassi]
    consigli: list[Consiglio]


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
    if errori:
        return RispostaCorrezione(valido=False, errori=errori, consigli=[])
    consigli = consigli_di_stile(richiesta.codice, richiesta.livello)
    return RispostaCorrezione(valido=True, errori=[], consigli=consigli)
