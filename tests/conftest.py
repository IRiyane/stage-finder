import pytest
from cryptography.fernet import Fernet

from src import cles


@pytest.fixture(autouse=True)
def isolement(tmp_path, monkeypatch):
    monkeypatch.setenv("STAGE_FINDER_BASE", str(tmp_path / "isole.db"))
    monkeypatch.setenv(cles.VARIABLE_MAITRESSE, Fernet.generate_key().decode())
    monkeypatch.setattr(cles, "VUES", set())
    monkeypatch.setattr(cles.keyring, "get_password", lambda *args: pytest.fail("trousseau Windows utilisé"))
    monkeypatch.setattr(cles.keyring, "set_password", lambda *args: pytest.fail("trousseau Windows utilisé"))
    for nom in cles.CHAMPS:
        monkeypatch.delenv(nom, raising=False)
