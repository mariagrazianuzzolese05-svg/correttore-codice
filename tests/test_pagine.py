"""Le pagine HTML: si aprono, sono scritte bene e hanno tutti i pezzi che userà il JS."""

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.grandezza import MAX_CARATTERI
from app.main import app
from app.pagine import STATICI, pagina

client = TestClient(app)

# Gli elementi HTML che non si chiudono (<meta>, <br>...).
VUOTI = {"meta", "link", "br", "hr", "img", "input", "source", "wbr"}
INDIRIZZI = {"/": "correggi.html", "/come-funziona": "come-funziona.html"}
# I soli siti esterni nominati: solo link che l'utente clicca, mai caricati
# dalla pagina (niente font o script da altri siti: niente dati a terzi).
LINK_ESTERNI = {
    "https://github.com/mariagrazianuzzolese05-svg/correttore-codice",
    "https://github.com/astral-sh/ruff",
}


class Lettore(HTMLParser):
    """Legge una pagina e controlla che ogni elemento aperto sia chiuso in ordine."""

    def __init__(self) -> None:
        super().__init__()
        self.aperti: list[str] = []
        self.errori: list[str] = []
        self.elementi: list[tuple[str, dict[str, str | None]]] = []
        self.testo: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.elementi.append((tag, dict(attrs)))
        if tag not in VUOTI:
            self.aperti.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self.aperti or self.aperti[-1] != tag:
            self.errori.append(f"</{tag}> chiude {self.aperti[-1:]}")
        else:
            self.aperti.pop()

    def handle_data(self, data: str) -> None:
        self.testo.append(data)

    def con(self, chiave: str) -> list[dict[str, str | None]]:
        return [a for _, a in self.elementi if chiave in a]

    def per_id(self, id_: str) -> tuple[str, dict[str, str | None]]:
        [trovato] = [(t, a) for t, a in self.elementi if a.get("id") == id_]
        return trovato


def leggi(indirizzo: str) -> Lettore:
    risposta = client.get(indirizzo)
    assert risposta.status_code == 200
    assert risposta.headers["content-type"] == "text/html; charset=utf-8"
    lettore = Lettore()
    lettore.feed(risposta.text)
    lettore.close()
    return lettore


@pytest.mark.parametrize("indirizzo", INDIRIZZI)
def test_la_pagina_e_scritta_bene(indirizzo: str) -> None:
    pagina = leggi(indirizzo)
    assert pagina.errori == []
    assert pagina.aperti == []
    [(primo, html)] = pagina.elementi[:1]
    assert (primo, html) == ("html", {"lang": "it"})
    ids = [a["id"] for a in pagina.con("id")]
    assert len(ids) == len(set(ids)), "due elementi con lo stesso id"
    # Ogni etichetta e ogni aria-labelledby puntano a un elemento che esiste.
    for a in pagina.con("for") + pagina.con("aria-labelledby"):
        assert (a.get("for") or a.get("aria-labelledby")) in ids
    # Ogni bottone è un bottone semplice: non invia moduli.
    for tag, a in pagina.elementi:
        if tag == "button":
            assert a["type"] == "button"


@pytest.mark.parametrize("indirizzo", INDIRIZZI)
def test_niente_da_altri_siti(indirizzo: str) -> None:
    pagina = leggi(indirizzo)
    # Quello che la pagina carica da sola (stile, icona, script) viene da qui.
    caricati = [
        a.get("href") or a.get("src")
        for t, a in pagina.elementi
        if t in {"script", "link", "img"}
    ]
    assert caricati == [
        "/statici/icona.svg",
        "/statici/stile.css",
        "/statici/tema.js",
        "/statici/pagina.js",
    ]
    for indirizzo_file in caricati:
        assert client.get(str(indirizzo_file)).status_code == 200
    fuori = [a for a in pagina.con("href") if "//" in (a["href"] or "")]
    assert {a["href"] for a in fuori} <= LINK_ESTERNI
    # Un link a un altro sito si apre in una scheda nuova, così il correttore
    # resta aperto; noopener: l'altro sito non può toccare la nostra pagina;
    # noreferrer: non gli diciamo da quale pagina arriva chi clicca.
    for a in fuori:
        assert a.get("target") == "_blank"
        assert a.get("rel") == "noopener noreferrer"
    # I link interni invece restano nella stessa scheda.
    assert all("target" not in a for a in pagina.con("href") if a not in fuori)


@pytest.mark.parametrize("indirizzo", INDIRIZZI)
def test_le_regole_di_sicurezza_della_pagina(indirizzo: str) -> None:
    intestazioni = client.get(indirizzo).headers
    assert intestazioni["content-security-policy"] == (
        "default-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'none'"
    )
    assert intestazioni["x-content-type-options"] == "nosniff"
    assert intestazioni["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize(
    ("file", "tipo"),
    [
        ("stile.css", "text/css; charset=utf-8"),
        ("icona.svg", "image/svg+xml"),
        ("logica.js", "text/javascript; charset=utf-8"),
        ("pagina.js", "text/javascript; charset=utf-8"),
        ("tema.js", "text/javascript; charset=utf-8"),
    ],
)
def test_i_file_statici(file: str, tipo: str) -> None:
    risposta = client.get(f"/statici/{file}")
    assert risposta.status_code == 200
    assert risposta.headers["content-type"] == tipo
    assert risposta.content == (STATICI / file).read_bytes()


def test_solo_i_file_della_cartella_statici() -> None:
    assert client.get("/statici/../main.py").status_code == 404
    assert client.get("/statici/non-esiste.css").status_code == 404


def test_il_limite_del_javascript_e_quello_del_server() -> None:
    logica = (STATICI / "logica.js").read_text(encoding="utf-8")
    [riga] = [r for r in logica.splitlines() if "const MAX_CARATTERI" in r]
    assert riga == f"export const MAX_CARATTERI = {MAX_CARATTERI};"


def test_lo_stile_ha_tutti_e_due_i_temi() -> None:
    stile = (STATICI / "stile.css").read_text(encoding="utf-8")
    assert "@media (prefers-color-scheme: dark)" in stile
    assert ':root[data-tema="scuro"]' in stile
    # Ogni colore del tema chiaro c'è anche nel tema scuro, nei due punti.
    chiaro = stile[: stile.index("@media (prefers-color-scheme: dark)")]
    nomi = set(re.findall(r"(--[\w-]+):\s*#", chiaro))
    for blocco in stile.split(":root")[2:4]:
        assert set(re.findall(r"(--[\w-]+):\s*#", blocco)) == nomi
    assert len(nomi) == 16


def test_ogni_classe_della_pagina_ha_il_suo_stile() -> None:
    stile = (STATICI / "stile.css").read_text(encoding="utf-8")
    classi_css = set(re.findall(r"\.([a-z][\w-]*)", stile))
    for indirizzo in INDIRIZZI:
        for a in leggi(indirizzo).con("class"):
            for classe in str(a["class"]).split():
                assert classe in classi_css, classe


@pytest.mark.parametrize(("indirizzo", "corrente"), list(INDIRIZZI.items()))
def test_il_menu_segna_la_pagina_in_cui_sei(indirizzo: str, corrente: str) -> None:
    pagina = leggi(indirizzo)
    segnate = [a["href"] for a in pagina.con("aria-current")]
    assert segnate == [indirizzo]
    assert pagina.per_id("cambia-tema") == (
        "button",
        {"type": "button", "id": "cambia-tema", "aria-label": "Passa al tema scuro"},
    )


def test_la_pagina_correggi_ha_tutti_i_pezzi() -> None:
    pagina = leggi("/")
    tag, area = pagina.per_id("codice")
    assert tag == "textarea"
    assert area["maxlength"] == str(MAX_CARATTERI)
    assert pagina.per_id("correggi")[0] == "button"
    assert pagina.per_id("modifica") == (
        "button",
        {"type": "button", "id": "modifica", "hidden": None},
    )
    assert pagina.per_id("codice-letto")[1]["hidden"] is None
    assert pagina.per_id("risultati")[1]["aria-live"] == "polite"
    for id_ in ["vuoto", "esito", "esito-titolo", "esito-testo", "fatto", "voci"]:
        pagina.per_id(id_)
    assert pagina.per_id("modello-voce")[0] == "template"
    assert pagina.per_id("modello-riga")[0] == "template"
    assert pagina.per_id("caratteri")[1]["aria-live"] == "polite"


def test_il_contatore_dice_il_limite_vero() -> None:
    testo = "".join(leggi("/").testo)
    assert f"0 / {MAX_CARATTERI:,} caratteri".replace(",", ".") in testo
    assert "0 / 100.000 caratteri" in testo


def test_il_modello_della_voce_ha_tutti_i_campi() -> None:
    # Le classi che il JS (PR 9c) riempie con i campi di una voce.
    pagina = leggi("/")
    classi = {a["class"] for a in pagina.con("class")}
    assert {
        "voce",
        "etichetta",
        "vai",
        "stessa-riga",
        "python",
        "messaggio",
        "prima",
        "dopo",
        "applica",
        "apri-perche",
        "perche",
    } <= classi
    [python] = [a for t, a in pagina.elementi if a.get("class") == "python"]
    # Il messaggio di Python è in inglese, come nell'editor.
    assert python["lang"] == "en"


def test_come_funziona_dice_le_cose_vere() -> None:
    testo = " ".join("".join(leggi("/come-funziona").testo).split())
    assert "non viene mai eseguito" in testo
    assert "non viene salvato" in testo
    assert "Se ci sono errori ti dico in quali righe" in testo
    assert "Ruff" in testo


def test_la_pagina_arriva_come_e_nel_file() -> None:
    risposta = pagina("come-funziona.html")
    file = Path(__file__).parent.parent / "app" / "pagine" / "come-funziona.html"
    assert bytes(risposta.body) == file.read_bytes()
    assert "Perché?" in bytes(risposta.body).decode("utf-8")
    assert risposta.media_type == "text/html"


def test_le_pagine_non_sono_nello_schema_dell_api() -> None:
    indirizzi = client.get("/openapi.json").json()["paths"]
    assert set(indirizzi) == {"/healthz", "/correggi"}


def test_la_pagina_che_non_c_e() -> None:
    assert client.get("/non-esiste").status_code == 404


def test_il_lettore_trova_l_html_scritto_male() -> None:
    # Il controllo di questo file deve accorgersi degli errori veri.
    lettore = Lettore()
    lettore.feed("<main><p>ciao</main><div>")
    assert lettore.errori == ["</main> chiude ['p']"]
    assert lettore.aperti == ["main", "p", "div"]
    vuoto = Lettore()
    vuoto.feed("</p>")
    assert vuoto.errori == ["</p> chiude []"]
    corretto = Lettore()
    corretto.feed("<p>a<br>b</p><meta charset='utf-8'>")
    assert (corretto.errori, corretto.aperti) == ([], [])
