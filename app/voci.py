from typing import Literal

from pydantic import BaseModel, Field, PrivateAttr

# Il tipo decide l'ordine nella lista "Cosa correggere": prima gli errori, poi
# quello che può rompersi, poi i consigli di stile.
Tipo = Literal["errore", "si rompe", "stile"]


class Correzione(BaseModel):
    """La correzione calcolata da Ruff sulle righe scritte dall'utente."""

    da_riga: int
    a_riga: int
    prima: str = Field(description="Le righe da_riga..a_riga come le ha scritte")
    dopo: str = Field(
        description="Il testo che prende il posto di quelle righe; vuoto = toglierle"
    )


class Esempio(BaseModel):
    """Un esempio scritto da noi, quando Ruff non sa correggere la riga."""

    prima: str
    dopo: str


class Voce(BaseModel):
    """Una voce della lista "Cosa correggere": errore, avviso o consiglio."""

    riga: int | None
    colonna: int | None
    tipo: Tipo
    regola: str = Field(
        description='"sintassi", "python" (avviso di Python) o il codice di Ruff'
    )
    messaggio: str = Field(description="La frase in italiano per chi impara")
    messaggio_python: str | None = Field(
        description="Il messaggio di Python in inglese, per errori e avvisi"
    )
    perche: str | None = Field(description='La spiegazione del bottone "Perché?"')
    testo_riga: str = Field(description="La riga come l'ha scritta; vuota se non c'è")
    correzione: Correzione | None
    esempio: Esempio | None
    link: str
    # Il nome di cui parla Ruff (es. `os` in "`os` imported but unused"). Resta
    # dentro il programma: non finisce nella risposta.
    _nome: str | None = PrivateAttr(default=None)
