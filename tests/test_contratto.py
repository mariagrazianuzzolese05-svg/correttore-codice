"""Il "contratto" pubblico dell'app: schema dell'API e frasi per chi impara.

mutmut non muta le funzioni con decoratore né quello che sta fuori dalle
funzioni (campi dei modelli, testi della documentazione, dizionari). Questi
test confrontano tutto con una copia salvata in tests/contratto/: se qualcosa
cambia per sbaglio la CI diventa rossa. Se cambia apposta, si rigenerano i file:

    python -m tests.test_contratto

Lo schema lo scrive FastAPI: anche aggiornando FastAPI può cambiare senza che
cambi il nostro codice. La CI rossa avvisa: si guarda la differenza e, se va
bene, si rigenera.
"""

import json
from pathlib import Path
from typing import Any

from app.consigli import FRASI
from app.main import app

CARTELLA = Path(__file__).parent / "contratto"
SCHEMA = CARTELLA / "openapi.json"
FRASI_SALVATE = CARTELLA / "frasi.json"


def leggi(file: Path) -> Any:
    return json.loads(file.read_text(encoding="utf-8"))


def scrivi(file: Path, dati: Any) -> None:
    testo = json.dumps(dati, ensure_ascii=False, indent=2, sort_keys=True)
    file.write_text(testo + "\n", encoding="utf-8")


def test_lo_schema_dell_api_non_cambia_per_sbaglio() -> None:
    assert app.openapi() == leggi(SCHEMA)


def test_le_frasi_non_cambiano_per_sbaglio() -> None:
    assert leggi(FRASI_SALVATE) == FRASI


if __name__ == "__main__":
    scrivi(SCHEMA, app.openapi())
    scrivi(FRASI_SALVATE, FRASI)
    print("Aggiornati", SCHEMA.name, "e", FRASI_SALVATE.name)
