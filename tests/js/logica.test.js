// Test della logica della pagina, con il test runner di Node (node --test).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  A_CAPO,
  MAX_CARATTERI,
  TIPI,
  altroTema,
  applica,
  caratteri,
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
} from "../../app/statici/logica.js";

const voce = (tipo, riga = 1) => ({ tipo, riga });

test("i caratteri si contano come in Python", () => {
  assert.equal(caratteri(""), 0);
  assert.equal(caratteri("abc"), 3);
  assert.equal(caratteri("è😀"), 2);
});

test("il contatore usa il punto delle migliaia", () => {
  assert.equal(MAX_CARATTERI, 100000);
  assert.equal(contatore(""), "0 / 100.000 caratteri");
  // In italiano il punto si mette da 5 cifre in su (regola di Intl, come nei browser).
  assert.equal(contatore("x".repeat(1234)), "1234 / 100.000 caratteri");
  assert.equal(contatore("x".repeat(12345)), "12.345 / 100.000 caratteri");
  assert.equal(contatore("😀"), "1 / 100.000 caratteri");
});

test("le righe si contano come sul server", () => {
  assert.deepEqual(righe("a\nb\r\nc\rd"), ["a", "b", "c", "d"]);
  assert.deepEqual(righe("a\nb\n"), ["a", "b"]);
  assert.deepEqual(righe("a\n\n"), ["a", ""]);
  assert.deepEqual(righe(""), [""]);
  assert.deepEqual(righe("\n"), [""]);
  assert.deepEqual("a\u2028b".split(A_CAPO), ["a\u2028b"]);
});

test("applica cambia solo le righe della correzione", () => {
  const codice = "uno\ndue\ntre\nquattro\n";
  const correzione = (da, a, dopo) => ({ da_riga: da, a_riga: a, prima: "", dopo });
  assert.equal(applica(codice, correzione(2, 3, "X")), "uno\nX\nquattro\n");
  assert.equal(applica(codice, correzione(1, 1, "X\nY")), "X\nY\ndue\ntre\nquattro\n");
  assert.equal(applica(codice, correzione(4, 4, "")), "uno\ndue\ntre\n");
  assert.equal(applica("a\r\nb\r\n", correzione(2, 2, "B")), "a\nB\n");
});

test("pezzi divide testo e codice", () => {
  assert.deepEqual(pezzi("usa `is None` qui"), [
    { testo: "usa " },
    { codice: "is None" },
    { testo: " qui" },
  ]);
  assert.deepEqual(pezzi("`x` e `y`"), [{ codice: "x" }, { testo: " e " }, { codice: "y" }]);
  assert.deepEqual(pezzi("niente codice"), [{ testo: "niente codice" }]);
  assert.deepEqual(pezzi(""), []);
  assert.deepEqual(pezzi("a``b"), [{ testo: "a" }, { testo: "b" }]);
});

test("ogni tipo ha etichetta e classe", () => {
  assert.deepEqual(TIPI, {
    errore: { etichetta: "Errore", classe: "errore" },
    "si rompe": { etichetta: "Può rompersi", classe: "si-rompe" },
    stile: { etichetta: "Consiglio", classe: "stile" },
  });
});

test("esito: un errore e niente altro", () => {
  assert.deepEqual(esito({ voci: [voce("errore")] }), {
    classe: "errore",
    titolo: "✗ C'è 1 errore da correggere",
    testo: "Python non riesce a leggere il codice: parti dagli errori.",
  });
});

test("esito: più errori con il resto", () => {
  const voci = [voce("errore"), voce("errore"), voce("si rompe"), voce("stile"), voce("stile")];
  assert.deepEqual(esito({ voci }), {
    classe: "errore",
    titolo: "✗ Ci sono 2 errori da correggere",
    testo:
      "Python non riesce a leggere il codice: parti dagli errori. " +
      "Sotto trovi anche 1 cosa che può rompersi e 2 consigli.",
  });
});

test("esito: senza errori", () => {
  assert.deepEqual(esito({ voci: [voce("si rompe"), voce("si rompe")] }), {
    classe: "ok",
    titolo: "✓ Nessun errore: Python riesce a leggerlo",
    testo: "Da migliorare: 2 cose che possono rompersi, dal più importante.",
  });
  assert.equal(esito({ voci: [voce("stile")] }).testo, "Da migliorare: 1 consiglio, dal più importante.");
  assert.equal(
    esito({ voci: [voce("errore"), voce("stile")] }).testo,
    "Python non riesce a leggere il codice: parti dagli errori. Sotto trovi anche 1 consiglio.",
  );
});

test("esito: tutto a posto", () => {
  assert.deepEqual(esito({ voci: [] }), {
    classe: "ok",
    titolo: "✓ Tutto a posto",
    testo: "Nessun errore e niente da migliorare. Bel lavoro!",
  });
});

test("stessa riga: il numero della prima voce sulla riga", () => {
  const voci = [voce("errore", 4), voce("si rompe", 4), voce("stile", 1), voce("stile", 4)];
  assert.deepEqual(stessaRiga(voci), [null, 1, null, 1]);
  assert.deepEqual(stessaRiga([]), []);
});

test("il segno della riga è il tipo più importante", () => {
  const voci = [voce("errore", 4), voce("stile", 4), voce("stile", 1), { tipo: "errore", riga: null }];
  assert.deepEqual([...segniDelleRighe(voci)], [
    [4, "errore"],
    [1, "stile"],
  ]);
});

test("il testo del bottone dice quali righe cambia", () => {
  assert.equal(testoApplica({ da_riga: 3, a_riga: 3 }), "Correggi la riga 3 così");
  assert.equal(testoApplica({ da_riga: 1, a_riga: 3 }), "Correggi le righe 1-3 così");
});

test("i messaggi quando il server non dà le voci", () => {
  assert.equal(messaggioDiErrore(429, "Aspetta 10 secondi"), "Aspetta 10 secondi");
  assert.equal(messaggioDiErrore(413, "Troppo grande"), "Troppo grande");
  assert.equal(
    messaggioDiErrore(422, "x"),
    "Il codice è vuoto o troppo lungo: al massimo 100.000 caratteri.",
  );
  assert.equal(messaggioDiErrore(0, "x"), "Il server non risponde: controlla la connessione e riprova.");
  assert.equal(messaggioDiErrore(500, "x"), "Qualcosa è andato storto sul server. Riprova tra poco.");
});

test("il tema", () => {
  assert.equal(temaIniziale("scuro", false), "scuro");
  assert.equal(temaIniziale("chiaro", true), "chiaro");
  assert.equal(temaIniziale(null, true), "scuro");
  assert.equal(temaIniziale("viola", false), "chiaro");
  assert.equal(altroTema("scuro"), "chiaro");
  assert.equal(altroTema("chiaro"), "scuro");
  assert.equal(etichettaTema("scuro"), "Passa al tema chiaro");
  assert.equal(etichettaTema("chiaro"), "Passa al tema scuro");
});
