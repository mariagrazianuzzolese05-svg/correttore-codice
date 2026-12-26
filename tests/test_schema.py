from typing import Any

import schemathesis

from app.main import app, limite

schema = schemathesis.openapi.from_asgi("/openapi.json", app)


@schema.parametrize()
def test_api_rispetta_lo_schema(case: Any) -> None:
    # Schemathesis manda centinaia di richieste: azzeriamo il conteggio a ogni caso,
    # così prova davvero l'API invece di ricevere sempre 429.
    limite.azzera()
    case.call_and_validate()
