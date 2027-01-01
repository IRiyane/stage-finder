(() => {
  const {norm, section, identify, sensitive, forbidden} = SF;
  if (forbidden(location.hostname)) return;
  const wait = ms => new Promise(resolve => setTimeout(resolve,ms));
  const visible = el => el.isConnected && el.getClientRects().length && !el.matches(":disabled,[readonly],[aria-disabled=true]")
    && !el.closest("[hidden],[inert],[aria-hidden=true]") && el.checkVisibility({checkOpacity:true, checkVisibilityCSS:true});
  const short = text => (text || "").trim().replace(/\s+/g," ").slice(0,180);
  const parent = el => el.parentElement || el.getRootNode().host;
  const text = el => short(el?.innerText || el?.textContent || el?.getAttribute("aria-label"));
  const targets = new Map();
  let href, sequence = 0;
  function all(root, out=[]) {
    for (const el of root.querySelectorAll("*")) {
      if (el.shadowRoot) all(el.shadowRoot,out);
      if (el.matches("input,textarea,select,button,[role=button],[role=combobox]")) out.push(el);
    }
    return out;
  }
  function nameOf(el) {
    const linked = (el.getAttribute("aria-labelledby") || "").split(/\s+/)
      .map(id => text(el.getRootNode().getElementById(id))).join(" ").trim();
    let label = el.labels?.[0];
    let content = "";
    if (label) {
      const copy = label.cloneNode(true);
      copy.querySelectorAll("select,textarea,input,button").forEach(node=>node.remove());
      content = copy.textContent;
    }
    return short(el.getAttribute("aria-label") || linked || content.trim() || el.placeholder ||
      el.title || el.name || el.id);
  }
  function context(el) {
    let date = "", hint = "";
    for (let node=parent(el); node && node !== document.body; node=parent(node)) {
      if (node.matches("fieldset,section,[role=group],[role=dialog],form,div,article,li")) {
        const heading = node.querySelector(":scope > :is(legend,h1,h2,h3,h4,h5,[role=heading]),:scope > header :is(h2,h3,h4,[role=heading])");
        const title = norm(node.getAttribute("aria-label") || text(heading));
        if (!date && /^(du|au|de|a|debut|fin|from|to|start|end|date de debut|date de fin)$/.test(title)) date = title;
        const group = section(title);
        if (group) return {group, date};
        if (!hint && node !== document.documentElement && !node.matches("form")) {
          hint = section(norm(node.getAttribute("data-automation-id") || node.id));
        }
      }
      if (node.matches("form,[role=dialog]")) break;
    }
    return {group:hint, date};
  }
  function action(el) {
    if (el.matches("button") && el.form && el.type !== "button") return "";
    if (el.closest("a,[role=link]")) return "";
    const label = norm(el.getAttribute("aria-label") || text(el) || el.title);
    if (!/^(ajouter|add)( |$)/.test(label) || /submit|envoyer|save|postuler|apply|enregistrer/.test(label)) return "";
    return section(label) || (/^(add|ajouter)( another| un element)?$/.test(label) && context(el).group);
  }
  function field(el, forced) {
    const kind = el.type || el.getAttribute("role");
    if (!["text","number","url","email","tel","month","date","textarea","select-one","radio","checkbox","file","combobox"].includes(kind)) return;
    const ctx = context(el);
    const group = forced || ctx.group || "";
    let label = nameOf(el);
    if (ctx.date && /^(annee|year|mois|month|mm|yyyy|aaaa)$/.test(norm(label))) label = ctx.date+" "+label;
    let option = "";
    if (kind === "radio") {
      option = label;
      label = text(el.closest("fieldset")?.querySelector("legend")) || el.closest("[role=radiogroup]")?.getAttribute("aria-label") || "";
    }
    const meta = norm([label,option,el.name,el.id,el.autocomplete,el.getAttribute("aria-describedby")].join(" "));
    const toggle = ["checkbox","radio"].includes(kind);
    const warning = toggle && sensitive.test(norm(text(el.closest("fieldset,[role=group],label") || el.parentElement)));
    if (!label || sensitive.test(meta) || warning || el.autocomplete?.includes("cc-") ||
        el.closest("[role=search]") || el.form?.querySelector('input[type=password]')) return;
    const key = identify(label, group, el.autocomplete);
    const existing = toggle ? el.checked : kind==="select-one" ? !!el.value && !/^(select|choose|selectionn|choisir|please select)/.test(norm(el.selectedOptions[0]?.text))
      : !!String(el.value || el.getAttribute("aria-valuetext") || "").trim();
    return {label,group,key,kind,existing,option,required:!!el.required || el.getAttribute('aria-required')==='true'};
  }

  function scan(forced="") {
    targets.clear();
    href = location.href;
    const fields=[], actions=[];
    const elements = all(document);
    const checked = new Set(elements.filter(e=>e.type==="radio" && e.checked).map(e=>e.name));
    for (const el of elements) {
      if (!visible(el)) continue;
      const id = ++sequence;
      if (el.matches("button,[role=button]")) {
        const group = action(el);
        if (group) {
          targets.set(id,{el,group});
          actions.push({id,group});
        }
        continue;
      }
      if (el.matches("[role=combobox]:not(input)") && el.querySelector("input")) continue;
      const f = field(el,forced);
      if (!f || f.kind==="radio" && checked.has(el.name)) continue;
      targets.set(id,{el,f,forced});
      fields.push({id,...f});
    }
    return {fields, actions};
  }

  async function add(id) {
    const t = targets.get(id);
    if (!t || href !== location.href || !visible(t.el) || action(t.el)!==t.group) throw Error("Page modifiée");
    const before = new Set(all(document).filter(visible));
    t.el.click();
    for (let i=0;i<20;i++) {
      await wait(125);
      if (all(document).some(e=>!before.has(e) && visible(e) && e.matches("input,textarea,select"))) break;
    }
    await wait(180);
    const result = scan(t.group);
    result.fields = result.fields.filter(f=>!before.has(targets.get(f.id).el));
    result.actions = [];
    return result;
  }
  function equivalent(value, expected) {
    return norm(value) === norm(expected) || (/^\d+$/.test(value) && /^\d+$/.test(expected) && Number(value)===Number(expected));
  }
  function activate(el, prop, value) {
    const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),prop)?.set;
    if (!setter) throw Error("Champ personnalisé");
    setter.call(el,value);
    for (const name of ["input","change"]) el.dispatchEvent(new Event(name,{bubbles:true,composed:true}));
  }
  async function write({id,value}) {
    const t=targets.get(id);
    if (!t || !value || location.href!==href || !visible(t.el)) return;
    const {el,f}=t;
    const now=field(el,t.forced);
    if (!now || now.existing || now.label!==f.label || now.kind!==f.kind || now.group!==f.group || now.option!==f.option) return;
    let verify;
    if (f.kind==="select-one") {
      const opts = [...el.options].filter(o=>!o.disabled && o.value);
      let matches = opts.filter(o=>equivalent(o.text,value));
      if (!matches.length) matches=opts.filter(o=>o.value===value);
      if (matches.length!==1) return;
      const chosen=matches[0].value;
      activate(el,"value",chosen);
      verify=()=>el.value===chosen;
    } else if (f.kind==="radio" || f.kind==="checkbox") {
      if (f.kind==="radio" && el.name && [...el.getRootNode().querySelectorAll("input:checked")].some(x=>x.name===el.name && x.form===el.form)) return;
      if (f.kind==="checkbox" && !["oui","yes","true"].includes(norm(value))) return;
      if (f.kind==="radio" && !equivalent(f.option,value)) return;
      activate(el,"checked",true);
      verify=()=>el.checked;
    } else if (el.getAttribute("role")==="combobox") {
      if (el.matches("input")) activate(el,"value",value);
      else el.click();
      await wait(430);
      const root = el.getRootNode().getElementById(el.getAttribute("aria-controls")) || el.closest("[role=combobox]")?.parentElement;
      const items = [...(root?.querySelectorAll("[role=option]") || [])].filter(o=>visible(o) && equivalent(text(o),value) && !o.matches("a,button[type=submit]"));
      if (items.length!==1) return;
      items[0].click();
      verify=()=>equivalent(el.value || text(el),value) && el.getAttribute("aria-expanded")!=="true";
    } else {
      if (f.kind==="file" || el.maxLength>0 && value.length>el.maxLength) return;
      if (["date","number","month","email","url"].includes(f.kind)) {
        const test=el.cloneNode();
        test.value=value;
        if (!test.value || !test.validity.valid) return;
      }
      activate(el,"value",value);
      verify=()=>el.value.replace(/\r/g,"")===value.replace(/\r/g,"");
    }
    return ()=>el.isConnected && verify() && el.getAttribute("aria-invalid")!=="true" && el.validity?.valid!==false;
  }
  async function fill(items) {
    const checks=[];
    for (const item of items) {
      try { checks.push(await write(item)); } catch { checks.push(null); }
    }
    await wait(480);
    return checks.map(fn=>Boolean(fn?.()));
  }
  async function attach({id,filename,encoded}) {
    const t=targets.get(id);
    if (!t || location.href!==href || !visible(t.el)) return false;
    const now=field(t.el,t.forced);
    if (now?.kind!=="file" || now.label!==t.f.label || now.existing || t.el.files.length) return false;
    const contents=Uint8Array.from(atob(encoded), c=>c.charCodeAt(0));
    const file=new File([contents],filename,{type:"application/pdf"});
    const files=new DataTransfer();
    files.items.add(file);
    activate(t.el,"files",files.files);
    await wait(500);
    return t.el.files[0]?.name===filename && t.el.files[0]?.size===file.size && t.el.validity.valid;
  }
  globalThis.sfPage={scan,add,fill,attach};
})();
