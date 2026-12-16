"""Tests unitaires du suivi des vidéos chez EdenAI : interprétation de l'état, attente, contrôle ponctuel.

Aucun appel réseau : le client HTTP et l'attente sont remplacés.
"""

import httpx
import pytest
from app.connector import eden_client as module_eden
from app.connector.eden_client import EdenAIClient


@pytest.fixture
def client_eden():
    return EdenAIClient(api_key="cle-de-test")  # pragma: allowlist secret


class TestInterpretation:

    def test_termine_avec_url(self, client_eden):
        donnees = {"status": "finished", "results": {"amazon": {"video_resource_url": "https://v/1.mp4", "cost": 0.4}}}
        assert client_eden._interpreter_statut_video(donnees, "amazon") == ("termine", "https://v/1.mp4", 0.4)

    def test_termine_sans_url_est_encore_en_cours(self, client_eden):
        donnees = {"status": "finished", "results": {"amazon": {}}}
        assert client_eden._interpreter_statut_video(donnees, "amazon") == ("en_cours", None, 0.0)

    def test_statut_failed_donne_un_echec(self, client_eden):
        donnees = {"status": "failed", "cost": 0.0}
        assert client_eden._interpreter_statut_video(donnees, "amazon") == ("echec", None, 0.0)

    def test_erreur_dans_les_resultats_meme_si_termine(self, client_eden):
        donnees = {"status": "finished", "results": {"amazon": {"error": "contenu refusé", "cost": 0.1}}}
        assert client_eden._interpreter_statut_video(donnees, "amazon") == ("echec", None, 0.1)

    def test_final_status_failed_donne_un_echec(self, client_eden):
        donnees = {"status": "finished", "results": {"amazon": {"final_status": "failed"}}}
        assert client_eden._interpreter_statut_video(donnees, "amazon") == ("echec", None, 0.0)

    def test_en_traitement(self, client_eden):
        assert client_eden._interpreter_statut_video({"status": "processing"}, "amazon") == ("en_cours", None, 0.0)


class ReponseFactice:
    def __init__(self, contenu):
        self.contenu = contenu

    def json(self):
        if isinstance(self.contenu, Exception):
            raise self.contenu
        return self.contenu


def installer_http(monkeypatch, reponses):
    """Remplace httpx.AsyncClient : renvoie les réponses dans l'ordre, la dernière se répète."""
    suivi = {"appels": 0}

    class ClientFactice:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, headers=None):
            indice = min(suivi["appels"], len(reponses) - 1)
            suivi["appels"] += 1
            reponse = reponses[indice]
            if isinstance(reponse, Exception) and not isinstance(reponse, ValueError):
                raise reponse
            return ReponseFactice(reponse)

    async def sans_attente(secondes):
        return None

    monkeypatch.setattr(module_eden.httpx, "AsyncClient", ClientFactice)
    monkeypatch.setattr(module_eden.asyncio, "sleep", sans_attente)
    return suivi


class TestAttente:

    @pytest.mark.asyncio
    async def test_renvoie_l_url_et_le_cout_quand_c_est_termine(self, client_eden, monkeypatch):
        installer_http(monkeypatch, [
            {"status": "processing"},
            {"status": "finished", "results": {"amazon": {"video_resource_url": "https://v/1.mp4", "cost": 0.4}}},
        ])
        assert await client_eden.attendre_video("pub-1", "amazon") == ("https://v/1.mp4", 0.4)

    @pytest.mark.asyncio
    async def test_renvoie_none_en_cas_d_echec(self, client_eden, monkeypatch):
        installer_http(monkeypatch, [{"status": "failed"}])
        assert await client_eden.attendre_video("pub-1", "amazon") == (None, 0.0)

    @pytest.mark.asyncio
    async def test_leve_timeout_au_bout_de_90_interrogations(self, client_eden, monkeypatch):
        suivi = installer_http(monkeypatch, [{"status": "processing"}])
        with pytest.raises(TimeoutError):
            await client_eden.attendre_video("pub-1", "amazon")
        assert suivi["appels"] == 90


class TestControlePonctuel:

    @pytest.mark.asyncio
    async def test_une_seule_interrogation(self, client_eden, monkeypatch):
        suivi = installer_http(monkeypatch, [
            {"status": "finished", "results": {"amazon": {"video_resource_url": "https://v/1.mp4", "cost": 0.4}}}
        ])
        assert await client_eden.verifier_statut_video("pub-1", "amazon") == ("termine", "https://v/1.mp4", 0.4)
        assert suivi["appels"] == 1

    @pytest.mark.asyncio
    async def test_fournisseur_injoignable_donne_inconnu(self, client_eden, monkeypatch):
        installer_http(monkeypatch, [httpx.ConnectError("réseau coupé")])
        assert await client_eden.verifier_statut_video("pub-1", "amazon") == ("inconnu", None, 0.0)

    @pytest.mark.asyncio
    async def test_reponse_illisible_donne_inconnu(self, client_eden, monkeypatch):
        installer_http(monkeypatch, [ValueError("pas du JSON")])
        assert await client_eden.verifier_statut_video("pub-1", "amazon") == ("inconnu", None, 0.0)

    @pytest.mark.asyncio
    async def test_reponse_qui_n_est_pas_un_objet_donne_inconnu(self, client_eden, monkeypatch):
        installer_http(monkeypatch, [["pas", "un", "objet"]])
        assert await client_eden.verifier_statut_video("pub-1", "amazon") == ("inconnu", None, 0.0)
