// La logica della pagina: solo funzioni che ricevono dati e restituiscono dati.
// Non toccano la pagina, così si provano con Node (tests/js) senza browser.
// Il collegamento con la pagina (click, testo nei riquadri) è in pagina.js.

// Lo stesso limite del server (app/grandezza.py, MAX_CARATTERI): un test
// Python controlla che i due numeri siano uguali.
export const MAX_CARATTERI = 100000;

const NUMERI = new Intl.NumberFormat("it-IT");

// I caratteri come li conta Python: una lettera accentata o un'emoji valgono 1
// (in JavaScript `"😀".length` è 2).
export function caratteri(testo) {
  return [...testo].length;
}

export function contatore(testo) {
  return `${NUMERI.format(caratteri(testo))} / ${NUMERI.format(MAX_CARATTERI)} caratteri`;
}

// Le righe come le conta il server: a capo con \n, \r\n o \r.
export const A_CAPO = /\r\n|\r|\n/;

export function righe(codice) {
  const tutte = codice.split(A_CAPO);
  // L'ultimo a capo non apre una riga nuova da mostrare.
  if (tutte.length > 1 && tutte[tutte.length - 1] === "") tutte.pop();
  return tutte;
}

// "Correggi la riga così": cambia solo le righe da_riga…a_riga, come
// app/correzioni.py (applica). Le altre righe restano come sono.
export function applica(codice, correzione) {
  const tutte = codice.split(A_CAPO);
  const nuove = correzione.dopo === "" ? [] : [correzione.dopo];
  tutte.splice(correzione.da_riga - 1, correzione.a_riga - correzione.da_riga + 1, ...nuove);
  return tutte.join("\n");
}

// Una frase con pezzi di codice tra apici inversi: "usa `is None`" diventa
// [{testo: "usa "}, {codice: "is None"}]. I pezzi vuoti si tolgono.
export function pezzi(frase) {
  return frase
    .split("`")
    .map((parola, i) => (i % 2 === 1 ? { codice: parola } : { testo: parola }))
    .filter((pezzo) => (pezzo.codice ?? pezzo.testo) !== "");
}

export const TIPI = {
  errore: { etichetta: "Errore", classe: "errore" },
  "si rompe": { etichetta: "Può rompersi", classe: "si-rompe" },
  stile: { etichetta: "Consiglio", classe: "stile" },
};

function quanti(n, uno, tanti) {
  return n === 1 ? `1 ${uno}` : `${n} ${tanti}`;
}

function elenco(parti) {
  return parti.length === 2 ? `${parti[0]} e ${parti[1]}` : parti[0];
}

// Il riquadro in cima alla lista: com'è andata, in una frase.
export function esito(risposta) {
  const conta = (tipo) => risposta.voci.filter((v) => v.tipo === tipo).length;
  const errori = conta("errore");
  const altre = [];
  if (conta("si rompe")) {
    altre.push(quanti(conta("si rompe"), "cosa che può rompersi", "cose che possono rompersi"));
  }
  if (conta("stile")) altre.push(quanti(conta("stile"), "consiglio", "consigli"));
  if (errori) {
    return {
      classe: "errore",
      titolo: errori === 1 ? "✗ C'è 1 errore da correggere" : `✗ Ci sono ${errori} errori da correggere`,
      testo:
        "Python non riesce a leggere il codice: parti dagli errori." +
        (altre.length ? ` Sotto trovi anche ${elenco(altre)}.` : ""),
    };
  }
  if (altre.length) {
    return {
      classe: "ok",
      titolo: "✓ Nessun errore: Python riesce a leggerlo",
      testo: `Da migliorare: ${elenco(altre)}, dal più importante.`,
    };
  }
  return { classe: "ok", titolo: "✓ Tutto a posto", testo: "Nessun errore e niente da migliorare. Bel lavoro!" };
}

// Per ogni voce, il numero (da 1) della prima voce prima di lei sulla stessa
// riga, oppure null. Serve per "Nella stessa riga c'è anche la voce N".
export function stessaRiga(voci) {
  return voci.map((voce, i) => {
    const prima = voci.findIndex((altra) => altra.riga === voce.riga);
    return prima < i ? prima + 1 : null;
  });
}

// Il tipo più importante per ogni riga (le voci arrivano già in ordine):
// colora il numero di riga nel codice letto.
export function segniDelleRighe(voci) {
  const segni = new Map();
  for (const voce of voci) {
    if (voce.riga !== null && !segni.has(voce.riga)) segni.set(voce.riga, voce.tipo);
  }
  return segni;
}

export function testoApplica(correzione) {
  return correzione.da_riga === correzione.a_riga
    ? `Correggi la riga ${correzione.da_riga} così`
    : `Correggi le righe ${correzione.da_riga}-${correzione.a_riga} così`;
}

// Cosa dire quando il server non risponde con le voci.
export function messaggioDiErrore(stato, dettaglio) {
  if (stato === 429 || stato === 413) return dettaglio;
  if (stato === 422) return "Il codice è vuoto o troppo lungo: al massimo 100.000 caratteri.";
  if (stato === 0) return "Il server non risponde: controlla la connessione e riprova.";
  return "Qualcosa è andato storto sul server. Riprova tra poco.";
}

// Il tema: quello scelto l'ultima volta, altrimenti quello del sistema.
export function temaIniziale(salvato, sistemaScuro) {
  if (salvato === "chiaro" || salvato === "scuro") return salvato;
  return sistemaScuro ? "scuro" : "chiaro";
}

export function altroTema(tema) {
  return tema === "scuro" ? "chiaro" : "scuro";
}

export function etichettaTema(tema) {
  return tema === "scuro" ? "Passa al tema chiaro" : "Passa al tema scuro";
}
