"""
Tests unitaires : nouvelles tentatives vers EdenAI (envoyer_edenai_avec_reessai).

Bilan de couverture du 11/12/2026 : cette fonction n'était jamais exécutée par les tests (les autres tests
la remplacent entièrement). C'est pourtant le chemin pris en prod quand EdenAI refuse la clé (401).
Le client HTTP est remplacé par une doublure : aucun appel réseau, aucune attente réelle.
"""
import httpx
import pytest
from app.connector import eden_client
from app.core.exceptions import ExternalServiceException


class _FauxClient:
    """Remplace httpx.AsyncClient : chaque POST rejoue la prochaine réponse (ou exception) prévue."""

    def __init__(self, scenario: list, appels: list):
        self._scenario = scenario
        self._appels = appels

    def __call__(self, *args, **kwargs):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, headers=None, json=None):
        self._appels.append(url)
        suivant = self._scenario.pop(0)
        if isinstance(suivant, Exception):
            raise suivant
        return suivant


def _reponse(statut: int, texte: str = "") -> httpx.Response:
    return httpx.Response(statut, text=texte, request=httpx.Request("POST", "https://edenai.test/v2/text"))


@pytest.fixture
def scenario(monkeypatch):
    """Installe la doublure ; renvoie (scénario à remplir, appels effectués, attentes demandées)."""
    reponses: list = []
    appels: list = []
    attentes: list = []

    async def fausse_attente(secondes):
        attentes.append(secondes)

    monkeypatch.setattr(eden_client.httpx, "AsyncClient", _FauxClient(reponses, appels))
    monkeypatch.setattr(eden_client.asyncio, "sleep", fausse_attente)
    return reponses, appels, attentes


async def _envoyer(max_retries=3):
    return await eden_client.envoyer_edenai_avec_reessai(
        "https://edenai.test/v2/text", headers={}, payload={}, max_retries=max_retries, backoff=2
    )


@pytest.mark.asyncio
async def test_succes_du_premier_coup(scenario):
    reponses, appels, attentes = scenario
    reponses.append(_reponse(200, "{}"))

    resultat = await _envoyer()

    assert resultat.status_code == 200
    assert len(appels) == 1
    assert attentes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("statut", [400, 401, 402, 403])
async def test_erreur_4xx_remontee_sans_reessai(scenario, statut):
    """Clé retirée, crédit épuisé, requête refusée : réessayer ne sert à rien, abandon immédiat en 503."""
    reponses, appels, attentes = scenario
    reponses.append(_reponse(statut, "old API key, rotate it"))

    with pytest.raises(ExternalServiceException) as erreur:
        await _envoyer()

    assert erreur.value.status_code == 503
    assert len(appels) == 1
    assert attentes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("statut", [429, 500, 503])
async def test_erreur_temporaire_reessayee_puis_succes(scenario, statut):
    """429 et 5xx sont réessayés, avec une attente croissante entre les essais."""
    reponses, appels, attentes = scenario
    reponses.extend([_reponse(statut), _reponse(statut), _reponse(200, "{}")])

    resultat = await _envoyer(max_retries=3)

    assert resultat.status_code == 200
    assert len(appels) == 3
    assert attentes == [1, 2]


@pytest.mark.asyncio
async def test_erreur_reseau_reessayee(scenario):
    reponses, appels, _ = scenario
    reponses.extend([httpx.ConnectError("connexion refusée"), _reponse(200, "{}")])

    resultat = await _envoyer()

    assert resultat.status_code == 200
    assert len(appels) == 2


@pytest.mark.asyncio
async def test_abandon_en_503_apres_le_dernier_essai(scenario):
    """Le fournisseur reste en panne : autant d'essais que prévu, pas d'attente après le dernier, puis 503."""
    reponses, appels, attentes = scenario
    reponses.extend([_reponse(502), httpx.ReadTimeout("délai dépassé"), _reponse(500)])

    with pytest.raises(ExternalServiceException) as erreur:
        await _envoyer(max_retries=3)

    assert erreur.value.status_code == 503
    assert len(appels) == 3
    assert attentes == [1, 2]
