(() => {
  const labels = {
    personal: {first:"Prénom", last:"Nom", email:"E-mail", phone:"Téléphone", city:"Ville", zip:"Code postal",
      address:"Adresse", country:"Pays de résidence", linkedin:"LinkedIn", github:"GitHub", website:"Portfolio",
      available:"Disponible à partir du", until:"Fin au plus tard", duration:"Durée proposée en mois", skills:"Compétences"},
    work: {company:"Entreprise", role:"Intitulé du poste", location:"Lieu", start:"Début", end:"Fin", description:"Missions"},
    study: {school:"Établissement", degree:"Diplôme", field:"Spécialisation", location:"Lieu", start:"Début", end:"Fin", description:"Description"},
    custom: {question:"Question exacte", answer:"Réponse validée"}
  };
  const norm = s => String(s ?? "").replace(/([a-z])([A-Z])/g,"$1 $2").normalize("NFD")
    .replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
  const forbidden = host => ["linkedin.com","indeed","indeed.com","indeed.fr","indeed.co.uk","indeed.ca"]
    .some(d => host === d || host.endsWith("."+d)) || /(^|\.)indeed\./i.test(host);
  const sensitive = /\b(consent\w*|agree\w*|terms|privacy|confidentialite|accepte\w*|certifi\w*|atteste|autorise\w*|declaration|rgpd|gdpr|newsletter|marketing|signature|ethni\w*|disability|handicap|veteran|gender|genre|sexe|race|religion|birth|naissance|nationalit\w*|citizen\w*|visa|sponsor\w*|work permit|autorisation|salary|salaire|remuneration|password|passe|otp|captcha|verification|security|securite sociale|bank|bancaire|identite|politique|accept|legal notice|conditions|acknowledge|opt in|opt out|communication|subscribe|receive|recevoir|confirme que|attest|declare|criminal|casier|reference|referent|emergency|urgence|mot de passe|login|pin)\b/;
  const section = t => /\b(experiences?|employment history|work history|previous employment|professional background|parcours professionnel|historique professionnel|emplois precedents)\b/.test(t) ? "work"
    : /\b(education|formations?|enseignement|academic background|etudes|scolarite|parcours academique)\b/.test(t) ? "study" : "";
  const rules = [
    ["first", /^(prenom( ?s)?|first name|given names?|firstname|forename)( en caracteres romains| en alphabet latin| latin script)?$/],
    ["last", /^(nom( de famille)?|family name|last name|lastname|surname)( en caracteres romains| en alphabet latin| latin script)?$/],
    ["full", /^(nom complet|full name|name|nom et prenom|prenom et nom)$/],
    ["email", /^(votre |your |confirmer |confirm )?(adresse |address )?(e mail|email|courriel|adresse electronique|mail)( address| de contact| personnel| confirmation)?$/],
    ["phone", /^(?:numero (?:de )?)?(?:telephone|tel|portable|mobile|phone|cell phone)(?: mobile| portable| number| phone| personnel| principal)?$/],
    ["zip", /\b(postal code|zip code|code postal|postcode)\b/],
    ["linkedin", /\blinked ?in\b/], ["github", /\bgithub\b/],
    ["website", /^(portfolio|personal website|site web|website|lien portfolio)$/],
    ["address", /^(adresse|address|adresse ligne 1|street address|address line 1|adresse postale)$/],
    ["city", /^(ville|commune|city|town|localite|lieu|localisation)( de residence)?$/],
    ["country", /^(pays|country|pays de residence|country of residence|country region)$/],
    ["until", /^(fin de disponibilite|date de fin de stage|available until|latest end date)$/],
    ["available", /^(date de disponibilite|disponibilite|disponible a partir du|debut du stage|date de debut( souhaitee)?( du stage)?|available from|earliest start date|availability date|start date)$/],
    ["duration", /^(duree( du stage| souhaitee)?( en mois| mois)?|internship duration( in months)?|duration in months)$/],
    ["skills", /^(skills|competences|technical skills|competences techniques)$/],
    ["company", /^(entreprise|societe|employeur|company|company name|organization|organisation|employer|employer name|nom de l (entreprise|employeur))$/],
    ["role", /^(intitule( du poste)?|poste|titre|titre du poste|fonction|job title|title|position|role|poste occupe)$/],
    ["school", /^(etablissement( d enseignement)?|ecole|universite|nom de l ecole|institution|school( name)?|university|school or university|school university)$/],
    ["degree", /^(diplome( prepare)?|degree|qualification|diploma)$/],
    ["field", /^(specialite|domaine d etude[s]?|specialisation|discipline|field of study|major|domaine|filiere)$/],
    ["location", /^(lieu|localisation|location|city|ville|emplacement)$/],
    ["description", /^(description( du poste)?|missions|responsabilites|responsibilities|role description|job description|resume des missions)$/]
  ];
  function identify(name, group, auto) {
    const n = norm(name).replace(/\b(obligatoire|required|optional|facultatif|requis)\b/g,"").trim();
    if (sensitive.test(n)) return "";
    if (group) {
      if (/^(du|de|depuis|from)( mois| month| annee| year| mm| yyyy| aaaa)?$/.test(n) ||
          /\b(debut|start)\b/.test(n)) return "start";
      if (/^(au|a|to|jusqu a)( mois| month| annee| year| mm| yyyy| aaaa)?$/.test(n) ||
          /\b(fin|end)\b/.test(n)) return "end";
    }
    const key = rules.find(([k,re]) => (k in labels[group || "personal"] || !group && k === "full") && re.test(n))?.[0];
    if (key || group) return key || "";
    return ({"given-name":"first","family-name":"last",email:"email",tel:"phone","address-level2":"city",
      "postal-code":"zip","country-name":"country","address-line1":"address"})[auto] || "";
  }
  globalThis.SF = {labels, norm, forbidden, sensitive, section, identify};
})();
