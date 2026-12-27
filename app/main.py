from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from app.avvisi import avvisi_di_python, togli_doppioni
from app.consigli import Consiglio, Livello, consigli_di_stile
from app.correttore import ErroreSintassi, controlla_sintassi
from app.grandezza import MESSAGGIO, LimiteGrandezza
from app.limite import (
    FINESTRA_SECONDI,
    MESSAGGI,
    RICHIESTE_AL_MINUTO,
    LimiteRichieste,
    ip_del_cliente,
)

app = FastAPI(title="correttore-codice")
app.add_middleware(LimiteGrandezza)

MAX_CARATTERI = 20_000

limite = LimiteRichieste(RICHIESTE_AL_MINUTO, FINESTRA_SECONDI)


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


# "pragma: no mutate" su Retry-After: mutmut prova "retry-after" e "RETRY-AFTER",
# ma i nomi degli header HTTP non distinguono maiuscole e minuscole e Starlette
# li scrive comunque in minuscolo. Nessun input cambia il risultato: mutante
# equivalente vero.
# "async def": FastAPI la esegue nel ciclo principale, una richiesta alla volta,
# invece che in thread paralleli; così due richieste nello stesso istante non
# possono leggere insieme lo stesso conteggio.
async def controlla_limite(request: Request) -> None:
    attesa = limite.attesa(ip_del_cliente(request))
    if attesa:
        raise HTTPException(
            status_code=429,
            detail=MESSAGGI["it"].format(secondi=attesa),
            headers={"Retry-After": str(attesa)},  # pragma: no mutate (vedi sopra)
        )


@app.post(
    "/correggi",
    dependencies=[Depends(controlla_limite)],
    responses={
        400: {"description": "Il corpo della richiesta non è testo UTF-8 valido"},
        413: {"description": MESSAGGIO},
        429: {
            "description": "Troppe correzioni in poco tempo: aspetta i secondi indicati in Retry-After"
        },
    },
)
def correggi(richiesta: RichiestaCorrezione) -> RispostaCorrezione:
    return correggi_codice(richiesta.codice, richiesta.livello)


# Le funzioni con @app.get / @app.post solo chiamano una funzione normale:
# mutmut salta le funzioni con decoratore, così la logica viene mutata lo stesso.
def correggi_codice(codice: str, livello: Livello) -> RispostaCorrezione:
    errori = controlla_sintassi(codice)
    if errori:
        return RispostaCorrezione(valido=False, errori=errori, consigli=[])
    consigli = consigli_di_stile(codice, livello)
    avvisi = togli_doppioni(consigli, avvisi_di_python(codice))
    tutti = sorted(consigli + avvisi, key=lambda c: (c.riga, c.colonna))
    return RispostaCorrezione(valido=True, errori=[], consigli=tutti)
