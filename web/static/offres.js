(() => {
  const cartes = [...document.querySelectorAll(".liste-offres .offre")];
  const panneau = document.querySelector(".apercu");
  const large = matchMedia("(min-width: 1150px)");
  let active, attente;

  async function afficher(carte) {
    if (!large.matches || !carte) return;
    active?.classList.remove("selection");
    active = carte;
    carte.classList.add("selection");
    const lien = carte.querySelector(".offre-titre");
    panneau.hidden = false;
    panneau.querySelector("#fiche").href = lien.href;
    panneau.querySelector("h2").textContent = lien.textContent;
    const texte = panneau.querySelector(".description");
    texte.textContent = "Chargement…";
    panneau.scrollTop = 0;
    attente?.abort();
    attente = new AbortController();
    try {
      const reponse = await fetch("/api/apercu/" + encodeURIComponent(carte.id.slice(2)), {signal: attente.signal});
      if (!reponse.ok) throw Error();
      const infos = await reponse.json();
      if (active === carte) texte.textContent = infos.description || "Description disponible sur le site de l’entreprise.";
    } catch (erreur) {
      if (erreur.name !== "AbortError" && active === carte) texte.textContent = "Aperçu indisponible. Ouvre la fiche complète.";
    }
  }

  for (const carte of cartes) {
    carte.querySelector(".offre-titre").addEventListener("click", event => {
      if (!large.matches || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      afficher(carte);
    });
  }
  document.addEventListener("keydown", event => {
    if (!active || !large.matches || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey ||
        event.target.closest("input, select, button, textarea, [contenteditable]")) return;
    if (event.key === "j" || event.key === "k") {
      const suivante = cartes[cartes.indexOf(active) + (event.key === "j" ? 1 : -1)];
      if (suivante) {
        afficher(suivante);
        suivante.scrollIntoView({block: "nearest"});
      }
    }
    if (event.repeat) return;
    if (event.key === "s") active.querySelector("button.enregistrer:not([formaction])")?.click();
    if (event.key === "o") active.querySelector(".offre-pied a")?.click();
    if (event.key === "Enter" && event.target === document.body) panneau.querySelector("#fiche").click();
  });
  function initialiser() {
    afficher(cartes.find(c => "#" + c.id === location.hash) || active || cartes[0]);
  }
  large.addEventListener("change", initialiser);
  initialiser();
})();
