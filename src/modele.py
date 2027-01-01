"""Encodeur E5 local. Seule la commande d'installation utilise le réseau."""
import hashlib
import threading
from functools import lru_cache
from pathlib import Path

REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
DOSSIER = Path(__file__).resolve().parents[1] / ".venv" / "e5" / REVISION
FICHIERS = {
    "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
VERROU = threading.Lock()


def installer():
    import requests
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, attendu in FICHIERS.items():
        cible = DOSSIER / Path(nom).name
        if cible.exists() and hashlib.sha256(cible.read_bytes()).hexdigest() == attendu:
            continue
        url = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{REVISION}/{nom}"
        reponse = requests.get(url, timeout=120)
        reponse.raise_for_status()
        if hashlib.sha256(reponse.content).hexdigest() != attendu:
            raise ValueError(f"Fichier invalide : {nom}")
        temporaire = cible.with_suffix(".part")
        temporaire.write_bytes(reponse.content)
        temporaire.replace(cible)


def disponible():
    return all((DOSSIER / Path(nom).name).is_file() for nom in FICHIERS)


@lru_cache(maxsize=1)
def charger():
    from tokenizers import Tokenizer
    import onnxruntime as ort
    jetons = Tokenizer.from_file(str(DOSSIER / "tokenizer.json"))
    jetons.enable_truncation(max_length=512)
    jetons.enable_padding(pad_id=jetons.token_to_id("<pad>"), pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    session = ort.InferenceSession(str(DOSSIER / "model_quantized.onnx"), options,
                                   providers=["CPUExecutionProvider"])
    return jetons, session


def encoder(textes):
    import numpy as np
    with VERROU:
        jetons, session = charger()
        lot = jetons.encode_batch(textes)
        ids = np.asarray([x.ids for x in lot], dtype=np.int64)
        masque = np.asarray([x.attention_mask for x in lot], dtype=np.int64)
        entrees = {"input_ids": ids, "attention_mask": masque, "token_type_ids": np.zeros_like(ids)}
        sortie = session.run(None, {x.name: entrees[x.name] for x in session.get_inputs()})[0]
    somme = (sortie * masque[..., None].astype(np.float32)).sum(axis=1)
    return somme / np.maximum(np.linalg.norm(somme, axis=1, keepdims=True), 1e-9)


@lru_cache(maxsize=64)
def requete(texte):
    return encoder(["query: " + texte])[0]


if __name__ == "__main__":
    installer()
    print("E5", requete("stage data science").shape)
