const $=id=>document.getElementById(id);
const {labels,norm}=SF;
let tab,profil,origin,report,choices=[],generation=0;
const index={work:0,study:0};
const node=(tag,parent,content="",cls="")=>{
  const el=document.createElement(tag);
  el.className=cls; el.textContent=content; parent.append(el); return el;
};
function status(message,cls="") {
  $("status").textContent=message; $("status").className=cls;
}
function error() {
  $("fill").hidden=true;
  status("Accès impossible ou page modifiée. Rouvre l’extension sur le formulaire.","warn");
}
async function inject(func,...args) {
  const [out]=await chrome.scripting.executeScript({target:{tabId:tab.id},func,args});
  if(out.error || out.result===undefined) throw Error("Page inaccessible");
  return out.result;
}
async function page(method,arg) {
  return inject((expected,method,value)=>{
    if (location.origin!==expected || !globalThis.sfPage) throw Error("Nouvelle page");
    return sfPage[method](value);
  },origin,method,arg);
}
function format(f,key,value) {
  if(!value) return "";
  if(!["start","end","available","until"].includes(key)) return value;
  const [y,m,d]=value.split("-");
  const n=norm(f.label);
  if(/\b(year|annee|yyyy|aaaa)\b/.test(n)) return /^\d{4}$/.test(y)?y:"";
  if(/\b(month|mois|mm)\b/.test(n)) return m || "";
  if(f.kind==="date") return d?value:"";
  if(f.kind==="month") return m?y+"-"+m:"";
  if(!m) return value;
  return d?[d,m,y].join("/"):[m,y].join("/");
}
function options(f,manual=false) {
  const result=[];
  function add(group,key,title,value) {
    const answer=format(f,key,value);
    if(answer) result.push({group,key,title,answer});
  }
  if(!["checkbox","radio"].includes(f.kind)) {
    for(const group of ["personal","work","study"]) {
      const data=group==="personal"?profil.personal:profil[group][index[group]];
      if(!data) continue;
      for(const [key,name] of Object.entries(labels[group])) add(group,key,name,data[key]);
      if(group==="personal" && data.first && data.last) add(group,"full","Nom complet",data.first+" "+data.last);
    }
  }
  for (const o of profil.custom) {
    if (!o.question || !o.answer || SF.sensitive.test(norm(o.question))) continue;
    if (f.kind==="radio" && norm(f.option)!==norm(o.answer)) continue;
    if (f.kind==="checkbox" && !["oui","yes","true"].includes(norm(o.answer))) continue;
    if (manual || norm(o.question)===norm(f.label)) add("custom","custom",o.question,o.answer);
  }
  return result;
}
function selected() {
  return choices.filter(c=>c.box.checked && c.sel.value).map(c=>({id:c.f.id,value:c.answers[+c.sel.value].answer}));
}
function fileField(f) {
  const box=node("div",$("files"),"","box");
  node("p",box,f.label);
  if (!/\b(cv|resume|curriculum vitae)\b/.test(norm(f.label)) || /motivation|cover letter/.test(norm(f.label))) {
    node("small",box,"À joindre directement sur le site.");return;
  }
  const btn=node("button",box,"Joindre mon CV de session");
  btn.onclick=async()=>{
    const {pdf}=await chrome.storage.session.get("pdf");
    if (!pdf) return status("Choisis un PDF dans Mon profil ou joins-le sur le site.","warn");
    if(!confirm("Joindre « "+pdf.filename+" » sur "+origin+" ? Le site peut recevoir le PDF immédiatement.")) return;
    btn.disabled=true;
    try {
      const ok=await page("attach",{id:f.id,...pdf});
      status(ok?"Fichier détecté dans le champ. Vérifie son chargement.":"Vérifie le PDF sur le site.",ok?"ok":"warn");
    } catch {error();}
  };
}
function count() {
  const n=selected().length;
  $("fill").hidden=!n;
  $("fill").textContent="Remplir "+n+" champ"+(n>1?"s":"");
}
function renderField(f) {
  const answers=options(f,true);
  const exact=answers.findIndex(a=>a.group==="custom" && norm(a.title)===norm(f.label));
  const key=f.key || f.guess;
  const proposed=exact>=0?exact:answers.findIndex(a=>a.group===(f.group || "personal") && a.key===key);
  if(f.kind==="radio" && exact<0) {
    if(!report.fields.some(x=>x.kind==="radio" && x.label===f.label && options(x).length) &&
        report.fields.find(x=>x.kind==="radio" && x.label===f.label)===f)
      node("p",$("fields"),f.label+" · choix manuel","note");
    return;
  }
  const card=node("div",$("fields"),"","box");
  const label=node("label",card);
  const box=node("input",label); box.type="checkbox";
  node("span",label,f.label+(f.required?" *":""));
  const sel=node("select",card); sel.setAttribute("aria-label",f.label);
  sel.add(new Option("À compléter ou associer…",""));
  answers.forEach((a,i)=>sel.add(new Option((a.group==="work"?"Exp. · ":a.group==="study"?"Études · ":"")+a.title,String(i))));
  const note=node("small",card);
  const toggle=["checkbox","radio"].includes(f.kind);
  function preview() {
    box.disabled=!sel.value;
    note.textContent=sel.value?answers[+sel.value].answer:"";
  }
  if(proposed>=0) {
    sel.value=String(proposed);
    box.checked=!toggle && (exact>=0 || !!f.key);
  }
  preview();
  if(f.guess && proposed>=0 && exact<0) note.textContent="Suggestion E5 · "+note.textContent;
  sel.onchange=()=>{preview();box.checked=!!sel.value;count()};
  box.onchange=count;
  choices.push({f,card,sel,box,answers,note});
}
function render() {
  choices=[];
  for(const id of ["actions","pick","fields","files"]) $(id).replaceChildren();
  const fields=report.fields.filter(f=>!f.existing);
  for(const group of ["work","study"]) {
    const name=group==="work"?"Expérience":"Formation";
    const items=profil[group];
    const action=report.actions.find(a=>a.group===group);
    if (!action && !fields.some(f=>f.group===group)) continue;
    if(!items.length) {node("p",$("pick"),name+" à renseigner dans Mon profil.","note");continue;}
    const picker=node("label",$("pick"),name,"box");
    const sel=node("select",picker);
    items.forEach((o,i)=>sel.add(new Option(o.company || o.school || o.role || o.degree || name+" "+(i+1),String(i))));
    sel.value=String(index[group]);
    sel.onchange=()=>{ index[group]=Number(sel.value); render(); };
    if(action) {
      const btn=node("button",$("actions"),"+ Ouvrir une fiche "+name.toLowerCase());
      btn.onclick=async()=>{
        btn.disabled=true;
        try { await scan(action.id); } catch {error();}
      };
    }
  }
  for (const f of fields) {
    if(f.kind==="file") {fileField(f);continue;}
    renderField(f);
  }
  // Deux éditeurs d'expérience ouverts en même temps ne doivent pas recevoir la même fiche.
  for(const c of choices) {
    if(c.f.group && choices.some(b=>b!==c && b.f.group===c.f.group && b.f.key===c.f.key &&
      norm(b.f.label)===norm(c.f.label))) c.box.checked=false;
  }
  const kept=report.fields.filter(f=>f.existing).length;
  status((fields.length?fields.length+" champ(s) à examiner":"Aucun champ vide reconnu")+
    (kept?" · "+kept+" déjà renseigné(s)":""));
  count();
}
async function suggest(fields,version) {
  if(!profil.e5) return;
  const missing=fields.filter(f=>!f.key && !f.existing && !["checkbox","radio","file"].includes(f.kind) &&
    f.label.length<=110 && !/@|\d{6}/.test(f.label) && !options(f).some(a=>a.group==="custom")).slice(0,20);
  if(!missing.length) return;
  $("engine").textContent="Recherche locale de correspondances…";
  try {
    const res=await fetch("http://127.0.0.1:8000/api/extension/libelles",{
      method:"POST",redirect:"error",credentials:"omit",signal:AbortSignal.timeout(8000),
      headers:{"Content-Type":"application/json","X-Stage-Finder":"libelles"},
      body:JSON.stringify(missing.map(f=>f.label))
    });
    if(!res.ok) throw Error();
    const guesses=await res.json();
    if(version!==generation) return;
    missing.forEach((f,i)=>{
      const c=choices.find(c=>c.f===f);
      if(!c || c.sel.value || !guesses[i]) return;
      const k=c.answers.findIndex(a=>a.key===guesses[i] && a.group===(f.group||"personal"));
      if(k<0) return;
      f.guess=guesses[i];c.sel.value=String(k);c.box.disabled=false;
      c.note.textContent="Suggestion E5 · "+c.answers[k].answer;
    });
    $("engine").textContent="E5 local · les suggestions sont à cocher après relecture.";
  } catch {
    if(version===generation) $("engine").textContent="E5 indisponible · les règles et le choix manuel restent actifs.";
  }
}
async function scan(id) {
  const version=++generation;
  $("engine").textContent="";
  $("fill").hidden=true;
  status("Lecture du formulaire…");
  const data=await page(id?"add":"scan",id||$("section").value);
  if(version!==generation) return;
  report=data;
  render();
  if(id && !report.fields.length) status("Ouvre la fiche sur le site puis clique sur Réanalyser.","warn");
  suggest(report.fields,version);
}
$("profile").onclick=()=>chrome.runtime.openOptionsPage();
$("scan").onclick=()=>scan().catch(error);
$("section").onchange=()=>scan().catch(error);
$("fill").onclick=async()=>{
  const todo=selected();
  if(!todo.length) return;
  $("fill").disabled=true;
  $("scan").disabled=true;
  ++generation;
  try {
    const done=await page("fill",todo);
    let ok=0;
    todo.forEach((item,i)=>{
      const c=choices.find(c=>c.f.id===item.id);
      if(done[i]) {ok++; c.sel.disabled=true;c.box.checked=false;c.box.disabled=true;}
      c.note.className=done[i]?"ok":"warn";
      c.note.textContent=done[i]?"✓ Valeur vérifiée":"À vérifier sur le site";
    });
    count();
    $("engine").textContent="";
    status(ok+" / "+todo.length+" vérifié(s). Vérifie les autres champs et valide toi-même sur le site.",ok===todo.length?"ok":"warn");
  } catch {error();}
  finally {$("fill").disabled=false;$("scan").disabled=false;}
};
async function start(){
  [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  const url=new URL(tab.url);
  origin=url.origin; $("site").textContent=url.host;
  ({profil}=await chrome.storage.local.get("profil"));
  const cv=origin==="http://127.0.0.1:8000" && url.pathname==="/cv";
  if(!profil || cv) {
    $("welcome").hidden=false;
    if(!cv) $("import").textContent="Ouvrir Mon CV dans Stage Finder";
    $("import").onclick=async()=>{
      if(!cv) return chrome.tabs.create({url:"http://127.0.0.1:8000/cv"});
      try {
        const data=await inject(()=>location.origin==="http://127.0.0.1:8000" && location.pathname==="/cv" &&
          document.getElementById("profil-extension")?.textContent || "");
        if(!data) return status("Valide d’abord ton profil dans Stage Finder.","warn");
        await chrome.storage.session.set({draft:JSON.parse(data)});
        await chrome.runtime.openOptionsPage();
      } catch {error();}
    };
    return;
  }
  if (SF.forbidden(url.hostname) || (url.protocol!=="https:" && !["127.0.0.1","localhost"].includes(url.hostname))) {
    status("Préremplissage désactivé sur cette page.");return;
  }
  await chrome.scripting.executeScript({target:{tabId:tab.id},files:["champs.js","page.js"]});
  $("review").hidden=false;
  await scan();
}
start().catch(error);
