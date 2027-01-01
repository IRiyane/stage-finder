const $ = id => document.getElementById(id);
const titles={personal:"Coordonnées et stage",work:"Expériences",study:"Formations",custom:"Questions et réponses"};
const node=(tag,parent,content="",cls="")=>{
  const el=document.createElement(tag);
  el.className=cls; el.textContent=content; parent.append(el); return el;
};
function record(parent, group, data={}) {
  const box=node("div",parent,"","box grid");
  box.dataset.group=group;
  for (const [key,title] of Object.entries(SF.labels[group])) {
    const large=["description","skills","answer"].includes(key);
    const label=node("label",box,title,large?"wide":"");
    const el=node(large?"textarea":"input",label);
    el.name=key;
    if (large) el.rows=4;
    if (["available","until"].includes(key)) el.type="date";
    if (["start","end"].includes(key)) el.placeholder="AAAA-MM ou AAAA";
    if (key==="email") el.type="email";
    el.value=data[key] || "";
  }
  if(group!=="personal") node("button",box,"Retirer cette fiche","danger").onclick=()=>box.remove();
}
async function init() {
  const {profil}=await chrome.storage.local.get("profil");
  const {draft,pdf}=await chrome.storage.session.get(["draft","pdf"]);
  $("pdfName").textContent=pdf?.filename || "";
  $("removePdf").hidden=!pdf;
  $("removePdf").onclick=async()=>{
    await chrome.storage.session.remove("pdf");
    $("pdf").value="";$("pdfName").textContent="";$("removePdf").hidden=true;
  };
  $("draft").hidden=!draft;
  $("e5").checked=profil?.e5!==false;
  for(const [group,title] of Object.entries(titles)) {
    const section=node("section",$("editor"));
    const head=node("div",section,"","row");
    node("h2",head,title);
    if(group==="custom") node("p",section,"Recopie la question mot pour mot. Pour un choix, indique le texte exact de l’option. Les consentements restent manuels.","note");
    const records=node("div",section);
    const data=draft?.[group] ?? profil?.[group];
    if(group==="personal") record(records,group,data);
    else {
      node("button",head,"+ Ajouter").onclick=()=>record(records,group);
      (data || []).forEach(o=>record(records,group,o));
    }
  }
  $("save").onclick=async()=>{
    const profil={personal:{},work:[],study:[],custom:[],e5:$("e5").checked};
    for(const box of document.querySelectorAll("[data-group]")) {
      const group=box.dataset.group;
      const o={};
      for(const input of box.querySelectorAll("input,textarea")) {
        if(!input.reportValidity()) return;
        o[input.name]=input.value.trim();
      }
      if(group==="personal") profil.personal=o;
      else if(Object.values(o).some(Boolean)) profil[group].push(o);
    }
    if(!Object.values(profil.personal).some(Boolean) && !profil.work.length && !profil.study.length && !profil.custom.length){
      $("status").textContent="Ajoute au moins une réponse."; return;
    }
    const file=$("pdf").files[0];
    if (file) {
      if (file.size>6*1024*1024 || await file.slice(0,5).text()!=="%PDF-") {
        $("status").textContent="Choisis un PDF de 6 Mo maximum.";return;
      }
      const reader=new FileReader();
      const encoded=await new Promise((resolve,reject)=>{
        reader.onload=()=>resolve(reader.result.split(",")[1]);
        reader.onerror=reject;
        reader.readAsDataURL(file);
      });
      await chrome.storage.session.set({pdf:{filename:file.name,encoded}});
      $("pdfName").textContent=file.name;$("removePdf").hidden=false;$("pdf").value="";
    }
    await chrome.storage.local.set({profil});
    await chrome.storage.session.remove("draft");
    $("draft").hidden=true;
    $("status").textContent="Enregistré sur cet appareil.";
  };
  $("clear").onclick=async()=>{
    if(!confirm("Effacer le profil local de cette extension ? Ton CV Stage Finder reste intact.")) return;
    await chrome.storage.local.remove("profil");
    await chrome.storage.session.remove(["draft","pdf"]);
    location.reload();
  };
}
init();
