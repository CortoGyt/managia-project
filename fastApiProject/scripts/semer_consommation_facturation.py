"""
Sème (ou supprime) des lignes de consommation FICTIVES dans le registre, pour tester la facturation mensuelle
sur une base de développement.

Exécuter depuis le répertoire `fastApiProject` :
  source ../.mangiavenv/bin/activate
  python scripts/semer_consommation_facturation.py <id_organisme_client> --periode 2026-09 --oui
  python scripts/semer_consommation_facturation.py <id_organisme_client> --supprimer --oui

Les lignes semées portent l'adresse e-mail `seed.facturation@test.local` : c'est ce qui permet de les
retrouver et de les supprimer. Ne jamais lancer ce script sur la base de production.
"""
import argparse
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.crud.consommation_crud import ConsommationCRUD
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)

EMAIL_SEMIS = "seed.facturation@test.local"
USD = 1_000_000

# (type, modèle, appels, tokens entrée, tokens sortie, coût total en USD)
LIGNES_A_SEMER = [
    (TypeConsommation.TEXT, "gpt-4o-mini", 3, 1200, 600, 2.40),
    (TypeConsommation.IMAGE, "dall-e-3", 2, 0, 0, 1.20),
    (TypeConsommation.VIDEO, "video-test", 1, 0, 0, 3.00),
]


def periode_par_defaut() -> str:
    dernier_jour = datetime.now(timezone.utc).date().replace(day=1) - timedelta(days=1)
    return f"{dernier_jour.year}-{dernier_jour.month:02d}"


def semer(registre: ConsommationCRUD, organism_id: str, periode: str) -> None:
    annee = int(periode[:4])
    mois = int(periode[5:7])
    date_ligne = datetime(annee, mois, 15, 10, 0, tzinfo=timezone.utc)
    for type_ligne, modele, appels, tokens_in, tokens_out, cout_usd in LIGNES_A_SEMER:
        cout_par_appel = round(cout_usd * USD / appels)
        for _ in range(appels):
            ligne = LigneConsommation(
                organism_id=organism_id,
                user_email=EMAIL_SEMIS,
                type=type_ligne,
                modelused=modele,
                tokens_in=tokens_in // appels,
                tokens_out=tokens_out // appels,
                statut=StatutConsommation.FINALISEE,
                cout_statut=StatutCout.FOURNI,
                cost_usd_micros=cout_par_appel,
                request_id=uuid.uuid4().hex,
                created_at=date_ligne,
                finalisee_at=date_ligne,
            )
            registre.ajouter(ligne.model_dump())
    print(f"{sum(ligne[2] for ligne in LIGNES_A_SEMER)} lignes semées pour l'organisme {organism_id} en {periode}.")


def supprimer(registre: ConsommationCRUD) -> None:
    resultat = registre.db.delete_many({"user_email": EMAIL_SEMIS})
    print(f"{resultat.deleted_count} ligne(s) semée(s) supprimée(s).")


def main() -> None:
    from app.core.config import settings

    if settings.APP_ENV == "prod":
        sys.exit("Refus : ce script sème des données fictives et ne doit jamais tourner avec APP_ENV=prod.")

    analyseur = argparse.ArgumentParser(description="Sème ou supprime des lignes de consommation fictives.")
    analyseur.add_argument("organism_id", help="Identifiant de l'organisme client à créditer de consommation")
    analyseur.add_argument("--periode", default=periode_par_defaut(), help="Mois AAAA-MM (défaut : mois précédent)")
    analyseur.add_argument("--supprimer", action="store_true", help="Supprime les lignes semées au lieu d'en créer")
    analyseur.add_argument("--oui", action="store_true", help="Confirme que la base ciblée est bien une base de développement")
    arguments = analyseur.parse_args()

    registre = ConsommationCRUD()
    nom_base = registre.db.database.name
    print(f"Base ciblée : {nom_base}")
    if not arguments.oui:
        print("Ajoute --oui pour confirmer que c'est une base de développement. Rien n'a été modifié.")
        sys.exit(1)

    if arguments.supprimer:
        supprimer(registre)
    else:
        semer(registre, arguments.organism_id, arguments.periode)


if __name__ == "__main__":
    main()
