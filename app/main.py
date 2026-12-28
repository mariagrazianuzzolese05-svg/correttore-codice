from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.avvisi import avvisi_di_python, togli_doppioni
from app.consigli import Livello, consigli_di_stile
from app.correttore import controlla_tutto
from app.correzioni import A_CAPO, da_mostrare, sulle_righe_scritte
from app.grandezza import MAX_CARATTERI, MESSAGGIO, LimiteGrandezza
from app.limite import (
    FINESTRA_SECONDI,
    MESSAGGI,
    RICHIESTE_AL_MINUTO,
    LimiteRichieste,
    ip_del_cliente,
)
from app.pagine import STATICI, pagina_come_funziona, pagina_correggi
from app.voci import Tipo, Voce

app = FastAPI(title="correttore-codice")
app.add_middleware(LimiteGrandezza)
# CSS, JavaScript e icona della pagina, così come sono nei file.
app.mount("/statici", StaticFiles(directory=STATICI), name="statici")

# Nella lista "Cosa correggere" prima gli errori, poi quello che può rompersi,
# poi i consigli; a parità di tipo in ordine di riga e di colonna.
ORDINE: dict[Tipo, int] = {"errore": 0, "si rompe": 1, "stile": 2}

limite = LimiteRichieste(RICHIESTE_AL_MINUTO, FINESTRA_SECONDI)


class RichiestaCorrezione(BaseModel):
    codice: str = Field(min_length=1, max_length=MAX_CARATTERI)
    livello: Livello = "principiante"


class RispostaCorrezione(BaseModel):
    valido: bool = Field(
        description="true se la sintassi è giusta; i consigli possono esserci lo stesso"
    )
    voci: list[Voce] = Field(description='La lista "Cosa correggere", già in ordine')


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Le pagine non sono parte dell'API: fuori dallo schema OpenAPI (e da Schemathesis).
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home() -> HTMLResponse:
    return pagina_correggi()


@app.get("/come-funziona", response_class=HTMLResponse, include_in_schema=False)
def come_funziona() -> HTMLResponse:
    return pagina_come_funziona()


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
    controllo = controlla_tutto(codice)
    errori = controllo.errori
    if not errori:
        altre = consigli_e_avvisi(codice, livello)
    elif controllo.codice_letto is None:
        # Dopo gli errori il codice non si legge: Ruff non può dare consigli.
        return RispostaCorrezione(valido=False, voci=errori)
    else:
        # I consigli si chiedono sulla copia letta (errori corretti o messi da
        # parte, mai eseguita): così gli errori non nascondono i consigli, nemmeno
        # quelli della stessa riga. Ogni voce mostra le righe come sono scritte.
        righe = A_CAPO.split(codice)
        altre = [
            sulle_righe_scritte(v, righe)
            for v in consigli_e_avvisi(controllo.codice_letto, livello)
            if da_mostrare(v, controllo.messe_da_parte, righe)
        ]
    voci = sorted(errori + altre, key=lambda v: (ORDINE[v.tipo], v.riga, v.colonna))
    return RispostaCorrezione(valido=not errori, voci=voci)


def consigli_e_avvisi(codice: str, livello: Livello) -> list[Voce]:
    """I consigli di Ruff e gli avvisi di Python, senza doppioni (codice valido)."""
    consigli = consigli_di_stile(codice, livello)
    return consigli + togli_doppioni(consigli, avvisi_di_python(codice))
