"""I bottoni della pagina in un browser vero: si clicca come farebbe una persona.

Alcuni test usano il server vero; altri rispondono al posto del server con
page.route, per provare risposte precise (un 429, la rete che cade, una voce
senza riga). L'ultimo test controlla che ogni pezzo di pagina.js e tema.js sia
stato eseguito almeno una volta: la copertura del JavaScript della pagina.
"""

import json
from collections.abc import Callable
from typing import Any, Literal

import pytest
from playwright.sync_api import Page, Route, expect

CODICE = (
    "def media(voti=[])\n"
    "    try:\n"
    "        return sum(voti) / len(voti)\n"
    "    except:\n"
    "        return None\n"
    "\n"
    "\n"
    "if media() == None:\n"
    '    print("nessun voto")\n'
)


def voce(**cambia: Any) -> dict[str, Any]:
    """Una voce come la manda il server, con i campi che servono al test."""
    base: dict[str, Any] = {
        "riga": 1,
        "colonna": 1,
        "tipo": "stile",
        "regola": "E711",
        "messaggio": "Usa `is None`.",
        "messaggio_python": None,
        "perche": None,
        "testo_riga": "x == None",
        "correzione": None,
        "esempio": None,
        "link": "https://docs.astral.sh/ruff/rules/",
    }
    return base | cambia


def rispondi(page: Page, stato: int, corpo: dict[str, Any]) -> None:
    """Il server finto: ogni POST /correggi riceve questa risposta."""

    def gestisci(route: Route) -> None:
        route.fulfill(
            status=stato, content_type="application/json", body=json.dumps(corpo)
        )

    page.route("**/correggi", gestisci)


def correggi(page: Page, codice: str) -> None:
    page.fill("#codice", codice)
    page.click("#correggi")


# --- Il tema ---


def test_il_bottone_cambia_tema_e_se_lo_ricorda(page: Page, indirizzo: str) -> None:
    page.emulate_media(color_scheme="light")
    page.goto(indirizzo)
    tema = page.locator("html")
    bottone = page.locator("#cambia-tema")
    expect(tema).to_have_attribute("data-tema", "chiaro")
    expect(bottone).to_have_attribute("aria-label", "Passa al tema scuro")
    bottone.click()
    expect(tema).to_have_attribute("data-tema", "scuro")
    expect(bottone).to_have_attribute("aria-label", "Passa al tema chiaro")
    # Si ricorda anche nell'altra pagina e dopo aver ricaricato.
    page.goto(indirizzo + "/come-funziona")
    expect(tema).to_have_attribute("data-tema", "scuro")
    page.locator("#cambia-tema").click()
    page.reload()
    expect(tema).to_have_attribute("data-tema", "chiaro")


def test_senza_scelta_vale_il_tema_del_sistema(page: Page, indirizzo: str) -> None:
    page.emulate_media(color_scheme="dark")
    page.goto(indirizzo)
    expect(page.locator("html")).to_have_attribute("data-tema", "scuro")
    expect(page.locator("#cambia-tema")).to_have_attribute(
        "aria-label", "Passa al tema chiaro"
    )


@pytest.mark.parametrize(
    ("sistema", "salvato", "atteso"),
    [
        ("light", "scuro", "scuro"),
        ("dark", "chiaro", "chiaro"),
        ("light", None, None),
        ("light", "blu", None),
    ],
)
def test_il_tema_salvato_arriva_prima_del_disegno(
    page: Page,
    indirizzo: str,
    sistema: Literal["light", "dark"],
    salvato: str | None,
    atteso: str | None,
) -> None:
    # tema.js è un normale script in <head>: mette il tema prima che la pagina
    # si disegni, quindi niente lampo del tema sbagliato. Qui pagina.js non
    # arriva, così si vede solo quello che fa tema.js.
    page.emulate_media(color_scheme=sistema)
    page.goto(indirizzo)
    if salvato is not None:
        page.evaluate(f"localStorage.setItem('tema', '{salvato}')")
    page.route("**/statici/pagina.js", lambda route: route.abort())
    page.reload()
    expect(page.locator("#codice")).to_be_visible()
    assert page.evaluate("document.documentElement.dataset.tema") == atteso


def test_senza_localstorage_il_tema_cambia_lo_stesso(
    page: Page, indirizzo: str
) -> None:
    # Alcuni browser bloccano localStorage (es. cookie disattivati): la pagina
    # non deve rompersi, solo non ricordare la scelta.
    page.add_init_script(
        "Object.defineProperty(window, 'localStorage', "
        "{get() { throw new Error('bloccato'); }})"
    )
    page.emulate_media(color_scheme="light")
    page.goto(indirizzo)
    page.click("#cambia-tema")
    expect(page.locator("html")).to_have_attribute("data-tema", "scuro")


# --- Correggi, con il server vero ---


def test_correggi_mostra_il_codice_e_la_lista(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    expect(page.locator("#esito-titolo")).to_have_text("✗ C'è 1 errore da correggere")
    expect(page.locator("#esito")).to_be_visible()
    expect(page.locator("#vuoto")).to_be_hidden()
    expect(page.locator("#codice")).to_be_hidden()
    expect(page.locator("#codice-letto")).to_be_visible()
    expect(page.locator("#modifica")).to_be_visible()
    righe = page.locator("#codice-letto .riga")
    expect(righe).to_have_count(9)
    expect(righe.nth(0).locator(".numero")).to_have_text("1")
    expect(righe.nth(7).locator(".testo")).to_have_text("if media() == None:")
    # Il numero di riga prende il colore del tipo più importante su quella riga.
    expect(righe.nth(0)).to_have_class("riga errore")
    expect(righe.nth(3)).to_have_class("riga stile")
    expect(righe.nth(1)).to_have_class("riga")
    etichette = page.locator(".voce .etichetta")
    expect(etichette).to_have_text(["Errore", "Può rompersi", "Consiglio", "Consiglio"])
    expect(page.locator(".voce").nth(0)).to_have_class("voce errore")
    expect(page.locator(".voce").nth(1)).to_have_class("voce si-rompe")
    expect(page.locator(".voce .vai")).to_have_text(
        ["Vai alla riga 1", "Vai alla riga 1", "Vai alla riga 4", "Vai alla riga 8"]
    )


def test_l_errore_mostra_python_in_alto(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    errore = page.locator(".voce").nth(0)
    expect(errore.locator(".python")).to_be_visible()
    expect(errore.locator(".python")).to_have_text("expected ':'")
    # Gli altri non hanno il messaggio di Python.
    # "hidden" vero, non solo invisibile perché vuoto.
    expect(page.locator(".voce").nth(2).locator(".python")).to_have_js_property(
        "hidden", True
    )


def test_due_voci_sulla_stessa_riga_lo_dicono(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    stessa = page.locator(".voce").nth(1).locator(".stessa-riga")
    expect(stessa).to_be_visible()
    expect(stessa).to_have_text("Nella stessa riga c'è anche la voce 1.")
    expect(page.locator(".voce").nth(0).locator(".stessa-riga")).to_have_js_property(
        "hidden", True
    )


def test_i_pezzi_di_codice_nelle_frasi(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    consiglio = page.locator(".voce").nth(3)
    expect(consiglio.locator(".messaggio code")).to_have_text(["is None", "==", "is"])


def test_hai_scritto_e_prova_cosi(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    consiglio = page.locator(".voce").nth(3)
    expect(consiglio.locator(".titoletto")).to_have_text(["Hai scritto", "Prova così"])
    expect(consiglio.locator(".prima")).to_have_text("if media() == None:")
    expect(consiglio.locator(".dopo")).to_have_text("if media() is None:")
    # E722: Ruff non sa correggerlo, quindi un nostro esempio e niente bottone.
    esempio = page.locator(".voce").nth(2)
    expect(esempio.locator(".titoletto")).to_have_text(["Per esempio", "Prova così"])
    expect(esempio.locator(".applica")).to_be_hidden()


def test_perche_si_apre_e_si_chiude(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    scheda = page.locator(".voce").nth(3)
    bottone = scheda.locator(".apri-perche")
    perche = scheda.locator(".perche")
    expect(perche).to_be_hidden()
    expect(bottone).to_have_attribute("aria-expanded", "false")
    bottone.click()
    expect(perche).to_be_visible()
    expect(bottone).to_have_attribute("aria-expanded", "true")
    expect(perche.locator("code").first).to_have_text("==")
    bottone.click()
    expect(perche).to_be_hidden()
    expect(bottone).to_have_attribute("aria-expanded", "false")


def test_vai_alla_riga_la_illumina(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    page.locator(".voce .vai").nth(3).click()
    righe = page.locator("#codice-letto .riga")
    expect(righe.nth(7)).to_have_class("riga stile evidenziata")
    # Un'altra riga: la prima si spegne.
    page.locator(".voce .vai").nth(2).click()
    expect(righe.nth(3)).to_have_class("riga stile evidenziata")
    expect(righe.nth(7)).to_have_class("riga stile")
    # Il link non cambia l'indirizzo della pagina.
    assert page.url == indirizzo + "/"


def test_vai_alla_riga_dopo_modifica_torna_al_codice_letto(
    page: Page, indirizzo: str
) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    page.click("#modifica")
    expect(page.locator("#codice")).to_be_visible()
    expect(page.locator("#codice")).to_be_focused()
    expect(page.locator("#codice-letto")).to_be_hidden()
    expect(page.locator("#modifica")).to_be_hidden()
    page.locator(".voce .vai").nth(0).click()
    expect(page.locator("#codice")).to_be_hidden()
    expect(page.locator("#codice-letto .riga").nth(0)).to_have_class(
        "riga errore evidenziata"
    )


def test_correggi_la_riga_cambia_solo_quella(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    page.locator(".voce").nth(0).locator(".applica").click()
    expect(page.locator("#fatto")).to_have_text("Riga 1 corretta.")
    expect(page.locator("#esito-titolo")).to_have_text(
        "✓ Nessun errore: Python riesce a leggerlo"
    )
    # Le altre voci restano, ricontrollate sul codice nuovo.
    expect(page.locator(".voce .etichetta")).to_have_text(
        ["Può rompersi", "Consiglio", "Consiglio"]
    )
    assert page.input_value("#codice") == CODICE.replace("voti=[])", "voti=[]):", 1)
    expect(page.locator("#codice-letto .riga").nth(0)).to_have_class(
        "riga si-rompe evidenziata"
    )
    expect(page.locator("#caratteri")).to_have_text("145 / 100.000 caratteri")


def test_tutto_corretto_un_passo_alla_volta(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    for _ in range(3):
        page.locator(".voce .applica:visible").first.click()
        expect(page.locator("#fatto")).to_be_visible()
    # B006 cambia una riga in tre: il numero delle righe dopo cresce.
    expect(page.locator(".voce .etichetta")).to_have_text(["Consiglio"])
    expect(page.locator(".voce .vai")).to_have_text(["Vai alla riga 6"])


def test_scrivere_cancella_i_risultati_vecchi(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE.replace("voti=[])", "voti=[]):"))
    page.locator(".voce").nth(2).locator(".applica").click()
    expect(page.locator("#fatto")).to_be_visible()
    page.click("#modifica")
    page.locator("#codice").press("Control+End")
    page.keyboard.type("x")
    expect(page.locator(".voce")).to_have_count(0)
    expect(page.locator("#esito")).to_be_hidden()
    expect(page.locator("#vuoto")).to_be_visible()
    expect(page.locator("#fatto")).to_be_hidden()
    expect(page.locator("#caratteri")).to_have_text("146 / 100.000 caratteri")


def test_tutto_a_posto(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, "x = 1\n")
    expect(page.locator("#esito-titolo")).to_have_text("✓ Tutto a posto")
    expect(page.locator("#esito")).to_have_class("ok")
    expect(page.locator(".voce")).to_have_count(0)


def test_il_contatore_conta_come_python(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    page.fill("#codice", "è😀")
    expect(page.locator("#caratteri")).to_have_text("2 / 100.000 caratteri")


def test_un_testo_con_html_resta_testo(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, 'print("<b>ciao</b>"\n')
    expect(page.locator(".voce .prima").first).to_contain_text("<b>ciao</b>")
    expect(page.locator("#codice-letto .testo").first).to_have_text(
        'print("<b>ciao</b>"'
    )
    expect(page.locator("#codice-letto b")).to_have_count(0)
    expect(page.locator(".voce .prima b")).to_have_count(0)


# --- Risposte precise, con il server finto ---


def test_una_voce_senza_riga_non_ha_vai(page: Page, indirizzo: str) -> None:
    rispondi(page, 200, {"valido": True, "voci": [voce(riga=None, colonna=None)]})
    page.goto(indirizzo)
    correggi(page, "x\n")
    # Prima si aspetta la voce: "nascosto" è vero anche per una cosa che non c'è ancora.
    expect(page.locator(".voce")).to_have_count(1)
    expect(page.locator(".voce .vai")).to_be_hidden()


def test_una_voce_oltre_l_ultima_riga_non_rompe(
    page: Page, indirizzo: str, problemi: list[str]
) -> None:
    rispondi(page, 200, {"valido": False, "voci": [voce(riga=5, tipo="errore")]})
    page.goto(indirizzo)
    correggi(page, "x\n")
    page.locator(".voce .vai").click()
    expect(page.locator(".riga.evidenziata")).to_have_count(0)
    assert problemi == []


def test_senza_correzione_ne_esempio_niente_prima_e_dopo(
    page: Page, indirizzo: str
) -> None:
    rispondi(page, 200, {"valido": True, "voci": [voce()]})
    page.goto(indirizzo)
    correggi(page, "x\n")
    scheda = page.locator(".voce")
    # Prima si aspetta la voce: "nascosto" è vero anche per una cosa che non c'è ancora.
    expect(scheda).to_have_count(1)
    expect(scheda.locator(".prima-e-dopo")).to_be_hidden()
    expect(scheda.locator(".applica")).to_be_hidden()
    expect(scheda.locator(".apri-perche")).to_be_hidden()


def test_correzione_su_piu_righe(page: Page, indirizzo: str) -> None:
    correzione = {"da_riga": 1, "a_riga": 2, "prima": "a\nb", "dopo": "c"}
    risposte = iter(
        [
            {"valido": True, "voci": [voce(correzione=correzione)]},
            {"valido": True, "voci": []},
        ]
    )

    def gestisci(route: Route) -> None:
        route.fulfill(
            status=200, content_type="application/json", body=json.dumps(next(risposte))
        )

    page.route("**/correggi", gestisci)
    page.goto(indirizzo)
    correggi(page, "a\nb\nd")
    bottone = page.locator(".voce .applica")
    expect(bottone).to_have_text("Correggi le righe 1-2 così")
    bottone.click()
    expect(page.locator("#fatto")).to_have_text("Righe 1-2 corrette.")
    assert page.input_value("#codice") == "c\nd"


def errore_del_server(stato: int, dettaglio: str | None) -> Callable[[Page, str], None]:
    def prova(page: Page, indirizzo: str) -> None:
        rispondi(page, stato, {"detail": dettaglio})
        page.goto(indirizzo)
        correggi(page, "x\n")

    return prova


def test_troppe_correzioni(page: Page, indirizzo: str) -> None:
    errore_del_server(429, "Troppe correzioni: aspetta 30 secondi.")(page, indirizzo)
    expect(page.locator("#esito-titolo")).to_have_text(
        "✗ Non sono riuscito a correggere"
    )
    expect(page.locator("#esito-testo")).to_have_text(
        "Troppe correzioni: aspetta 30 secondi."
    )
    expect(page.locator("#esito")).to_have_class("errore")
    # Il codice resta lì, modificabile, per riprovare.
    expect(page.locator("#codice")).to_be_visible()
    expect(page.locator("#codice")).to_be_editable()
    expect(page.locator("#correggi")).to_be_enabled()


def test_errore_del_server_cancella_la_lista_vecchia(
    page: Page, indirizzo: str
) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    expect(page.locator(".voce")).to_have_count(4)
    rispondi(page, 500, {"detail": "boom"})
    page.click("#modifica")
    page.click("#correggi")
    expect(page.locator("#esito-testo")).to_have_text(
        "Qualcosa è andato storto sul server. Riprova tra poco."
    )
    expect(page.locator(".voce")).to_have_count(0)


def test_la_rete_cade(page: Page, indirizzo: str) -> None:
    page.goto(indirizzo)
    correggi(page, CODICE)
    page.route("**/correggi", lambda route: route.abort())
    page.click("#modifica")
    page.click("#correggi")
    expect(page.locator("#esito-testo")).to_have_text(
        "Il server non risponde: controlla la connessione e riprova."
    )
    expect(page.locator("#esito-titolo")).to_have_text(
        "✗ Non sono riuscito a correggere"
    )
    expect(page.locator("#esito")).to_have_class("errore")
    expect(page.locator(".voce")).to_have_count(0)
    expect(page.locator("#correggi")).to_be_enabled()


def test_durante_l_attesa_niente_doppio_click_ne_modifiche(
    page: Page, indirizzo: str
) -> None:
    attese: list[Route] = []
    page.route("**/correggi", attese.append)
    page.goto(indirizzo)
    correggi(page, "x\n")
    expect(page.locator("#correggi")).to_be_disabled()
    expect(page.locator("#codice")).not_to_be_editable()
    expect(page.locator("#fatto")).to_be_hidden()
    page.wait_for_function("1")  # lascia arrivare la richiesta al gestore
    assert len(attese) == 1
    attese[0].fulfill(
        status=200, content_type="application/json", body='{"valido": true, "voci": []}'
    )
    expect(page.locator("#correggi")).to_be_enabled()


def test_vai_alla_riga_la_porta_a_meta_schermo(page: Page, indirizzo: str) -> None:
    # In un codice lungo la riga scelta finisce a metà dello schermo, non in
    # alto sotto l'intestazione.
    page.set_viewport_size({"width": 1280, "height": 700})
    page.goto(indirizzo)
    righe = [f"a{i} = {i}" for i in range(1, 200)]
    righe[149] = "if a1 == None:\n    pass"
    correggi(page, "\n".join(righe) + "\n")
    page.locator(".voce .vai").click()
    riga = page.locator("#codice-letto .riga").nth(149)
    expect(riga).to_have_class("riga stile evidenziata")
    scatola = riga.bounding_box()
    assert scatola
    centro = scatola["y"] + scatola["height"] / 2
    assert 300 < centro < 400
