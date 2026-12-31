// Il tema scelto l'ultima volta, messo prima che la pagina si disegni: così
// non si vede per un attimo il tema sbagliato. È un file a parte (non scritto
// dentro l'HTML) perché le regole di sicurezza bloccano gli script nella pagina.
// Se il browser non permette di leggere localStorage, resta il tema del sistema.
try {
  const tema = localStorage.getItem("tema");
  if (tema === "chiaro" || tema === "scuro") document.documentElement.dataset.tema = tema;
} catch {}
