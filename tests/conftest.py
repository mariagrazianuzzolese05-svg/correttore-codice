from collections.abc import Iterator

import pytest

from app.main import limite


@pytest.fixture(autouse=True)
def limite_pulito() -> Iterator[None]:
    """Ogni test parte con il conteggio delle richieste a zero."""
    limite.azzera()
    yield
    limite.azzera()
