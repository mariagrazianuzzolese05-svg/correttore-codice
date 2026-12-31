// Il collegamento tra la logica (logica.js) e la pagina: click, testo nei
// riquadri, richieste al server. Qui non si decide niente: ogni scelta è una
// funzione di logica.js, provata con Node. Questo file lo provano i test nel
// browser (tests/test_browser.py), che cliccano come una persona.
import {
  TIPI,
  altroTema,
  applica,
  contatore,
  esito,
  etichettaTema,
  messaggioDiErrore,
  pezzi,
  righe,
  segniDelleRighe,
  stessaRiga,
  temaIniziale,
  testoApplica,
} from "./logica.js";

const trova = (id) => document.getElementById(id);

// --- Il tema, in tutte e due le pagine ---

// Senza localStorage (bloccato dal browser) restituisce undefined: per
// temaIniziale vale come "nessuna scelta", quindi si usa il tema del sistema.
function temaSalvato() {
  try {
    return localStorage.getItem("tema");
  } catch {}
}

function salvaTema(tema) {
  try {
    localStorage.setItem("tema", tema);
  } catch {
    // Senza localStorage il tema cambia lo stesso, ma non si ricorda.
  }
}

let tema = temaIniziale(temaSalvato(), matchMedia("(prefers-color-scheme: dark)").matches);
const bottoneTema = trova("cambia-tema");

function mostraTema() {
  document.documentElement.dataset.tema = tema;
  bottoneTema.setAttribute("aria-label", etichettaTema(tema));
}

mostraTema();
bottoneTema.addEventListener("click", () => {
  tema = altroTema(tema);
  salvaTema(tema);
  mostraTema();
});

// --- La pagina Correggi ---

const area = trova("codice");
if (area) {
  const codiceLetto = trova("codice-letto");
  const bottoneCorreggi = trova("correggi");
  const bottoneModifica = trova("modifica");
  const caratteri = trova("caratteri");
  const vuoto = trova("vuoto");
  const riquadroEsito = trova("esito");
  const fatto = trova("fatto");
  const lista = trova("voci");
  const modelloRiga = trova("modello-riga");
  const modelloVoce = trova("modello-voce");

  // Una frase con pezzi di codice: testo normale e <code>, mai HTML scritto a
  // mano, così un testo che contiene "<script>" resta solo testo.
  function scriviFrase(dove, frase) {
    dove.replaceChildren(
      ...pezzi(frase).map((pezzo) => {
        if (pezzo.testo !== undefined) return document.createTextNode(pezzo.testo);
        const codice = document.createElement("code");
        codice.textContent = pezzo.codice;
        return codice;
      }),
    );
  }

  function mostraEsito(classe, titolo, testo) {
    riquadroEsito.className = classe;
    trova("esito-titolo").textContent = titolo;
    trova("esito-testo").textContent = testo;
    riquadroEsito.hidden = false;
    vuoto.hidden = true;
  }

  function pulisciRisultati() {
    lista.replaceChildren();
    riquadroEsito.hidden = true;
    fatto.hidden = true;
    vuoto.hidden = false;
  }

  function inModifica() {
    area.hidden = false;
    codiceLetto.hidden = true;
    bottoneModifica.hidden = true;
  }

  function inLettura() {
    area.hidden = true;
    codiceLetto.hidden = false;
    bottoneModifica.hidden = false;
  }

  function mostraCodice(codice, voci) {
    const segni = segniDelleRighe(voci);
    codiceLetto.replaceChildren(
      ...righe(codice).map((testo, i) => {
        const riga = modelloRiga.content.firstElementChild.cloneNode(true);
        riga.querySelector(".numero").textContent = String(i + 1);
        riga.querySelector(".testo").textContent = testo;
        if (segni.has(i + 1)) riga.classList.add(TIPI[segni.get(i + 1)].classe);
        return riga;
      }),
    );
  }

  // "Vai alla riga N": il codice letto torna visibile e la riga si illumina.
  function evidenzia(numero) {
    inLettura();
    for (const riga of codiceLetto.children) riga.classList.remove("evidenziata");
    const riga = codiceLetto.children[numero - 1];
    if (riga) {
      riga.classList.add("evidenziata");
      riga.scrollIntoView({ block: "center" });
    }
  }

  function mostraVoce(voce, numeroStessaRiga) {
    const scheda = modelloVoce.content.firstElementChild.cloneNode(true);
    const parte = (classe) => scheda.querySelector(`.${classe}`);
    scheda.classList.add(TIPI[voce.tipo].classe);
    parte("etichetta").textContent = TIPI[voce.tipo].etichetta;

    const vai = parte("vai");
    if (voce.riga === null) {
      vai.hidden = true;
    } else {
      vai.textContent = `Vai alla riga ${voce.riga}`;
      vai.addEventListener("click", (evento) => {
        evento.preventDefault();
        evidenzia(voce.riga);
      });
    }

    if (numeroStessaRiga !== null) {
      parte("stessa-riga").textContent = `Nella stessa riga c'è anche la voce ${numeroStessaRiga}.`;
      parte("stessa-riga").hidden = false;
    }
    if (voce.messaggio_python !== null) {
      parte("python").textContent = voce.messaggio_python;
      parte("python").hidden = false;
    }
    scriviFrase(parte("messaggio"), voce.messaggio);

    // "Hai scritto → Prova così": la correzione sulle righe dell'utente,
    // altrimenti un nostro esempio, altrimenti niente.
    const esempio = voce.correzione ?? voce.esempio;
    if (esempio === null) {
      parte("prima-e-dopo").hidden = true;
    } else {
      if (voce.correzione === null) scheda.querySelector(".titoletto").textContent = "Per esempio";
      parte("prima").textContent = esempio.prima;
      parte("dopo").textContent = esempio.dopo;
    }

    if (voce.correzione !== null) {
      const bottone = parte("applica");
      bottone.textContent = testoApplica(voce.correzione);
      bottone.hidden = false;
      bottone.addEventListener("click", () => correggiRiga(voce.correzione));
    }

    if (voce.perche !== null) {
      const apri = parte("apri-perche");
      const perche = parte("perche");
      scriviFrase(perche, voce.perche);
      apri.hidden = false;
      apri.addEventListener("click", () => {
        perche.hidden = !perche.hidden;
        apri.setAttribute("aria-expanded", String(!perche.hidden));
      });
    }
    return scheda;
  }

  function mostraRisposta(codice, risposta) {
    const { classe, titolo, testo } = esito(risposta);
    mostraEsito(classe, titolo, testo);
    mostraCodice(codice, risposta.voci);
    const stesse = stessaRiga(risposta.voci);
    lista.replaceChildren(...risposta.voci.map((voce, i) => mostraVoce(voce, stesse[i])));
    inLettura();
  }

  // Manda il codice al server e mostra la risposta. Durante l'attesa il codice
  // non si può cambiare, così la risposta parla sempre del codice mostrato.
  async function correggi() {
    const codice = area.value;
    bottoneCorreggi.disabled = true;
    area.readOnly = true;
    fatto.hidden = true;
    try {
      const risposta = await fetch("/correggi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ codice }),
      });
      if (risposta.ok) {
        mostraRisposta(codice, await risposta.json());
      } else {
        const corpo = await risposta.json();
        lista.replaceChildren();
        mostraEsito("errore", "✗ Non sono riuscito a correggere", messaggioDiErrore(risposta.status, corpo.detail));
      }
    } catch {
      lista.replaceChildren();
      mostraEsito("errore", "✗ Non sono riuscito a correggere", messaggioDiErrore(0));
    } finally {
      bottoneCorreggi.disabled = false;
      area.readOnly = false;
    }
  }

  // "Correggi la riga così": cambia solo quelle righe, poi si ricontrolla
  // tutto il codice (le altre voci restano, con i numeri di riga giusti).
  async function correggiRiga(correzione) {
    area.value = applica(area.value, correzione);
    caratteri.textContent = contatore(area.value);
    await correggi();
    fatto.textContent =
      correzione.da_riga === correzione.a_riga
        ? `Riga ${correzione.da_riga} corretta.`
        : `Righe ${correzione.da_riga}-${correzione.a_riga} corrette.`;
    fatto.hidden = false;
    evidenzia(correzione.da_riga);
  }

  area.addEventListener("input", () => {
    caratteri.textContent = contatore(area.value);
    pulisciRisultati();
  });
  bottoneCorreggi.addEventListener("click", correggi);
  bottoneModifica.addEventListener("click", () => {
    inModifica();
    area.focus();
  });
  caratteri.textContent = contatore(area.value);
}
