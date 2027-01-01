"""Essai local de l'extension MV3 avec Playwright et Chromium, aucune page de recruteur."""
import os
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient

from src import base
from src.app import app

EXT = str(Path(__file__).resolve().parents[1] / "extension")
SITE = "http://127.0.0.1:8000"

FORMULAIRE = """
<form onsubmit="event.preventDefault();window.submitted=true">
<label>Prénom<input id=first></label>
<label>Nom<input id=last></label>
<label>E-mail<input id=email type=email value="autre@example.test"></label>
<label>Disponibilité<input type=date id=date></label>
<label>Pays<select id=country><option value="">Choisir</option><option value=FR>France</option></select></label>
<label>Pourquoi ce stage ?<textarea id=why></textarea></label>
<label>Utilisez-vous Python ?<input type=checkbox id=python></label>
<label>J'accepte les conditions<input type=checkbox id=terms></label>
<label>CV<input type=file id=cv accept=".pdf"></label>
<label>Ville<input id=hidden hidden></label>
<label>Votre couleur préférée<input id=color></label>
<label>Code postal<input id=zip oninput="this.value=''"></label>
<section><h2>Expérience</h2><button id=add type=button>Ajouter</button></section>
<fieldset><legend>Education</legend><label>School<input id=school></label>
<label>Degree<input id=degree></label></fieldset>
<button>Envoyer</button>
</form>
<form><label>Mot de passe<input type=password id=pass></label><label>E-mail<input id=login></label></form>
<script>
document.getElementById("add").onclick=()=>setTimeout(()=>{
  const div=document.createElement("div");
  div.innerHTML='<label>Entreprise<input id=company></label><label>Intitulé du poste<input id=role></label><label>Du<input type=month id=start></label><label>Au<input type=month id=end></label><label>Description<textarea id=desc></textarea></label>';
  document.querySelector("section").append(div);
},120);
</script>
"""

def run():
    with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
        os.environ["STAGE_FINDER_BASE"] = str(Path(d) / "essai.db")
        # Le site et le formulaire sont interceptés avant tout accès réseau.
        client = TestClient(app, base_url=SITE)
        identifiant = base.creer_profil({"nom":"Jeanne Exemple", "criteres":{}, "competences":[],
            "experience":[{"titre":"Atelier – Technicienne","dates":{"debut":"2025-08","fin":"2025-08"},
                           "puces":["Mesures de précision"]}],
            "formation":[{"titre":"École Exemple – Ingénieur"}]})
        base.valider_profil(identifiant, ["Python"], {"debut":"2027-04-13"})
        ctx = pw.chromium.launch_persistent_context(str(Path(d)/"navigateur"), headless=True, channel="chromium",
                args=["--disable-extensions-except="+EXT, "--load-extension="+EXT])
        try:
            worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
            root = worker.url.rsplit("/",1)[0]
            seen=[]
            def route(r):
                req=r.request
                if req.url==SITE+"/cv":
                    return r.fulfill(content_type="text/html; charset=utf-8",body=client.get("/cv").text)
                if req.url==SITE+"/essai":
                    return r.fulfill(content_type="text/html; charset=utf-8",body=FORMULAIRE)
                if req.url==SITE+"/api/extension/libelles":
                    seen.append(req.post_data_json)
                    return r.fulfill(json=[None]*len(req.post_data_json))
                if req.url.startswith(root): return r.continue_()
                return r.abort()
            ctx.route("**/*",route)
            tab=ctx.pages[0]
            tab.goto(SITE+"/cv")
            def popup():
                tab.bring_to_front()
                with ctx.expect_page(timeout=7000) as result:
                    worker.evaluate("url=>chrome.tabs.create({url,active:false})",root+"/popup.html")
                p=result.value
                p.set_default_timeout(5000)
                p.on("pageerror",lambda error:print("Erreur popup",error))
                p.wait_for_load_state()
                return p
            p=popup()
            with ctx.expect_page(timeout=6000) as settings:
                p.locator("#import").click()
            editor=settings.value
            editor.set_default_timeout(5000)
            assert editor.locator('[name=first]').input_value()=="Jeanne"
            editor.locator('[name=country]').fill("France")
            editor.locator("#pdf").set_input_files({"name":"test.pdf","mimeType":"application/pdf","buffer":b"%PDF-1.7\n%%EOF"})
            editor.locator('[name=zip]').fill("75000")
            for q,a in [("Pourquoi ce stage ?","Réponse exacte"),("Utilisez-vous Python ?","Oui"),
                        ("J'accepte les conditions","Oui")]:
                editor.locator("section").nth(3).locator("button").first.click()
                editor.locator("[name=question]").last.fill(q)
                editor.locator("[name=answer]").last.fill(a)
            editor.locator("#save").click()
            editor.get_by_text("Enregistré sur cet appareil.").wait_for()
            editor.close()
            p.close()
            tab.goto(SITE+"/essai")
            p=popup()
            p.locator("#fields label").filter(has_text="Utilisez-vous Python").locator("input").check()
            p.locator("#fill").click()
            p.locator("#status").filter(has_text="vérifié").wait_for()
            print(p.locator("#status").inner_text())
            for k,v in dict(first="Jeanne",last="Exemple",email="autre@example.test",date="2027-04-13",
                            country="FR",why="Réponse exacte",pass_="",hidden="",color="",zip="",school="École Exemple",
                            login="",degree="Ingénieur").items():
                assert tab.locator("#"+k.rstrip("_")).input_value()==v,k
            assert tab.locator("#python").is_checked() and not tab.locator("#terms").is_checked()
            assert "À vérifier sur le site" in p.locator("body").inner_text()
            assert tab.locator("#cv").input_value()==""
            p.once("dialog",lambda d:d.accept())
            p.locator("#files button").click()
            p.locator("#status").filter(has_text="Fichier détecté").wait_for()
            assert tab.locator("#cv").input_value().endswith("test.pdf")
            p.locator("#actions button").click()
            p.locator("#fields label").filter(has_text="Entreprise").wait_for()
            p.locator("#fill").click()
            p.locator("#status").filter(has_text="vérifié").wait_for()
            for k,v in dict(company="Atelier",role="Technicienne",start="2025-08",end="2025-08",
                            desc="Mesures de précision").items():
                actual = tab.locator("#"+k).input_value()
                assert actual==v,(k, actual, p.locator("body").inner_text())
            assert not tab.evaluate("window.submitted")
            assert seen and all(x==["Votre couleur préférée"] for x in seen),seen
            print("OK MV3 : import, profil, règles, sélecteur, question, vérification, ajout dynamique et non-envoi.")
        finally:
            ctx.close()


if __name__=="__main__":
    run()
