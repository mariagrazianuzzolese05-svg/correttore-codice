"""Il "contratto" pubblico dell'app: schema dell'API e testi per chi impara.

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
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app import avvisi, correttore, grandezza
from app.consigli import FRASI
from app.main import app
from app.sintassi import SPIEGAZIONI
from app.spiegazioni import ESEMPI, PERCHE

CARTELLA = Path(__file__).parent / "contratto"
SCHEMA = CARTELLA / "openapi.json"
TESTI_SALVATI = CARTELLA / "testi.json"
TESTI = {
    "frasi": FRASI,
    "perche": PERCHE,
    "esempi": ESEMPI,
    "errori di sintassi": {nome: asdict(s) for nome, s in SPIEGAZIONI.items()},
    "messaggi": {
        "sintassi": correttore.NON_SI_LEGGE,
        "troppo complesso": correttore.TROPPO_COMPLESSO,
        "avviso di python": avvisi.MESSAGGIO,
        "troppo grande": grandezza.MESSAGGIO,
    },
    "link": {"sintassi": correttore.LINK, "avviso di python": avvisi.LINK},
}


def leggi(file: Path) -> Any:
    return json.loads(file.read_text(encoding="utf-8"))


def scrivi(file: Path, dati: Any) -> None:
    testo = json.dumps(dati, ensure_ascii=False, indent=2, sort_keys=True)
    file.write_text(testo + "\n", encoding="utf-8")


def test_lo_schema_dell_api_non_cambia_per_sbaglio() -> None:
    assert app.openapi() == leggi(SCHEMA)


def test_i_testi_non_cambiano_per_sbaglio() -> None:
    # In JSON le coppie (prima, dopo) degli esempi diventano liste.
    assert leggi(TESTI_SALVATI) == json.loads(json.dumps(TESTI))


if __name__ == "__main__":
    scrivi(SCHEMA, app.openapi())
    scrivi(TESTI_SALVATI, TESTI)
    print("Aggiornati", SCHEMA.name, "e", TESTI_SALVATI.name)
