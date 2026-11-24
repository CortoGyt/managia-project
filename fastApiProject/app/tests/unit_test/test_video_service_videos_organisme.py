"""
Tests de VideoService.obtenir_toutes_les_videos pour un Admin sans user_email : seuls les utilisateurs de l'organisme
qui ont un e-mail sont interrogés. Le comportement est resté identique après le remplacement de la compréhension
par une boucle for (style du projet).
"""

import asyncio
from types import SimpleNamespace

from app.services.video_service import VideoService


class FauxUserCrud:
    def obtenir_utilisateurs_par_organisme(self, organism_id):
        return [{"email": "a@test.fr"}, {"email": None}, {"nom": "sans e-mail"}, {"email": "b@test.fr"}]


class FauxUserCrudVide:
    def obtenir_utilisateurs_par_organisme(self, organism_id):
        return [{"email": None}, {"nom": "sans e-mail"}]


class FausseCrudVideos:
    def __init__(self):
        self.appels = []

    async def obtenir_toutes_les_videos_pour_emails(self, emails, sort_by, sort_direction):
        self.appels.append(emails)
        return ["videos"]


class TestVideosDeLOrganisme:
    def _admin(self):
        return SimpleNamespace(roles=["Admin"], email="admin@test.fr", organism_id="o1")

    def test_seuls_les_utilisateurs_avec_email_sont_interroges(self, monkeypatch):
        monkeypatch.setattr("app.services.video_service.UserCRUD", FauxUserCrud)
        service = VideoService.__new__(VideoService)
        service.crud = FausseCrudVideos()

        resultat = asyncio.run(service.obtenir_toutes_les_videos(current_user=self._admin()))

        assert resultat == ["videos"]
        assert service.crud.appels == [["a@test.fr", "b@test.fr"]]

    def test_sans_aucun_email_la_liste_est_vide(self, monkeypatch):
        monkeypatch.setattr("app.services.video_service.UserCRUD", FauxUserCrudVide)
        service = VideoService.__new__(VideoService)
        service.crud = FausseCrudVideos()

        resultat = asyncio.run(service.obtenir_toutes_les_videos(current_user=self._admin()))

        assert resultat == []
        assert service.crud.appels == []
