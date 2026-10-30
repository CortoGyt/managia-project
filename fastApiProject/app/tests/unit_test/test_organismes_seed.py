"""
Test du seed des organismes (M3 de l'audit du 30/10/2026).

Le seed est inséré tel quel dans organismes_db quand la collection est vide. Un organisme sans org_code
est invalide (champ obligatoire du modèle), ne peut recevoir aucun compte (matricule impossible à générer)
et fait échouer la construction de l'index unique_org_code dès qu'un second organisme est dans le même cas.
"""

import json
from pathlib import Path

from app.models.organismes_model import Organisme

SEED = Path(__file__).resolve().parents[2] / "connector" / "organismes_seed.json"


def _charger_seed() -> list[dict]:
    return json.loads(SEED.read_text(encoding="utf-8"))


def test_chaque_organisme_du_seed_est_un_organisme_valide():
    """Passe par le modèle Organisme : org_code et les autres champs obligatoires doivent être présents."""
    for document in _charger_seed():
        Organisme(**document)


def test_les_org_code_du_seed_sont_uniques():
    codes = [document["org_code"] for document in _charger_seed()]
    assert len(codes) == len(set(codes))
