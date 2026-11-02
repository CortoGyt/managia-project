"""
Test du fichier d'amorçage des modèles (connector/models_config.json), qui remplit la collection des modèles au
premier démarrage : chaque modèle actif doit pouvoir être instancié par la fabrique (sans champ manquant), son
endpoint doit correspondre à son type, et les modèles par défaut doivent exister dans le fichier.
"""

import json
from pathlib import Path

from app.factory.domain.exceptions import ModelConfigurationError
from app.factory.domain.factory.ai_model_factory import AIModelFactory

FICHIER = Path(__file__).resolve().parents[2] / "connector" / "models_config.json"

FRAGMENT_ENDPOINT_PAR_TYPE = {
    "text": "/text/generation",
    "image": "/image/generation",
    "video": "/video/generation",
}


def _charger():
    assert FICHIER.exists(), f"Fichier d'amorçage introuvable : {FICHIER}"
    return json.loads(FICHIER.read_text(encoding="utf-8"))


def _modeles_actifs(donnees):
    actifs = []
    for modele in donnees["models"]:
        if modele.get("is_active"):
            actifs.append(modele)
    return actifs


def test_chaque_modele_actif_peut_etre_instancie_par_la_fabrique():
    donnees = _charger()
    en_erreur = []
    for modele in _modeles_actifs(donnees):
        classe = AIModelFactory.MODEL_MAP.get(modele.get("type", "").lower())
        if classe is None:
            en_erreur.append(f"{modele.get('model_id')} : type inconnu {modele.get('type')!r}")
            continue
        try:
            classe(dict(modele))
        except ModelConfigurationError as erreur:
            en_erreur.append(f"{modele.get('model_id')} : {erreur.log_details}")

    assert en_erreur == [], "Modèles actifs inutilisables : " + " ; ".join(en_erreur)


def test_endpoint_de_chaque_modele_actif_correspond_a_son_type():
    donnees = _charger()
    en_erreur = []
    for modele in _modeles_actifs(donnees):
        endpoint = modele.get("endpoint", "")
        attendu = FRAGMENT_ENDPOINT_PAR_TYPE.get(modele.get("type", ""), "")
        if not endpoint.startswith("https://") or attendu not in endpoint:
            en_erreur.append(f"{modele.get('model_id')} : endpoint {endpoint!r} pour le type {modele.get('type')!r}")

    assert en_erreur == [], "Endpoints incohérents : " + " ; ".join(en_erreur)


def test_les_modeles_par_defaut_existent_dans_le_fichier():
    donnees = _charger()
    identifiants = []
    for modele in donnees["models"]:
        identifiants.append(modele["model_id"])

    manquants = []
    for type_modele, par_defaut in donnees["defaults"].items():
        for identifiant in par_defaut:
            if identifiant not in identifiants:
                manquants.append(f"{type_modele} : {identifiant}")

    assert manquants == [], "Modèles par défaut absents du fichier : " + " ; ".join(manquants)


def test_les_modeles_par_defaut_sont_actifs():
    donnees = _charger()
    actifs = []
    for modele in _modeles_actifs(donnees):
        actifs.append(modele["model_id"])

    inactifs = []
    for type_modele, par_defaut in donnees["defaults"].items():
        for identifiant in par_defaut:
            if identifiant not in actifs:
                inactifs.append(f"{type_modele} : {identifiant}")

    assert inactifs == [], "Modèles par défaut inactifs dans le fichier : " + " ; ".join(inactifs)
