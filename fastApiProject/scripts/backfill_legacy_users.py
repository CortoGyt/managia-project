#!/usr/bin/env python3
"""
Remplir les comptes utilisateurs hérités manquants avec les champs prenom, nom, matricule.

UTILISATION:
  EXÉCUTION SIMULÉE (par défaut):
    docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/rattraper_utilisateurs_historiques.py

  APPLIQUER LES MODIFICATIONS:
    docker exec -e PYTHONPATH=/fastApiProject api python /fastApiProject/scripts/rattraper_utilisateurs_historiques.py --apply

CONTEXTE:
  - 18+ comptes utilisateurs sont manquants des champs requis (prenom, nom, matricule)
  - Cela casse la validation UserInDB lors de la connexion (ValidationError → 500)
  - Le script remplit avec des valeurs temporaires sûres
  - Ignore les comptes qui ont déjà les 3 champs remplis (non nuls, non vides)

VALEURS PAR DÉFAUT:
  - prenom: "À renseigner" (clairement temporaire, français : "À remplir")
  - nom: "À renseigner"
  - matricule: "LEGACY-" + 8 derniers caractères de l'hexadécimal de l'ObjectId
    (utilise les portions aléatoires + compteur de l'ObjectId, garantit l'unicité)

CONTRAINTES:
  - Index unique sparse existe sur le champ matricule (vérifié via db.users_db.getIndexes())
  - Les matricules générés respectent cette contrainte
  - Ne PAS écraser les comptes avec les 3 champs déjà remplis
  - Avant --apply, le script valide que tous les matricules générés sont uniques
"""

import os
import sys

# Ajoute le répertoire racine du projet à sys.path pour que les imports fonctionnent
ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, ROOT)

from app.connector.connectorBDD import MongoAccess
from app.core.logger import get_logger

logger = get_logger(__name__)


def est_champ_vide(value):
    """Vérifie si un champ est manquant, None ou une chaîne vide."""
    return value is None or value == ""


def est_compte_a_rattraper(user_doc):
    """
    Détermine si un compte nécessite un remplissage.

    Retourne True si UN DES 3 champs (prenom, nom, matricule) est manquant/vide/null.
    Retourne False si TOUS LES 3 champs existent et sont non vides.
    """
    prenom = user_doc.get("prenom")
    nom = user_doc.get("nom")
    matricule = user_doc.get("matricule")

    needs_prenom = est_champ_vide(prenom)
    needs_nom = est_champ_vide(nom)
    needs_matricule = est_champ_vide(matricule)

    return needs_prenom or needs_nom or needs_matricule


def generer_matricule_historique(object_id):
    """
    Génère un matricule unique pour les comptes hérités.

    Format : LEGACY-<8 derniers caractères de l'hexadécimal de l'ObjectId>

    Utilise les 8 derniers caractères qui incluent les portions aléatoires + compteur de l'ObjectId,
    garantissant l'unicité même pour les comptes créés à quelques secondes d'intervalle.
    Format hexadécimal de l'ObjectId : [timestamp(8)][random(5)][counter(3)] = 24 caractères au total

    Exemple :
      ObjectId('507f1f77bcf86cd799439011') -> "LEGACY-99439011"  # pragma: allowlist secret
    """
    obj_id_hex = str(object_id)
    return f"LEGACY-{obj_id_hex[-8:]}"


def valider_unicite_matricules_generes(candidates):
    """
    Valide que tous les matricules générés sont uniques au sein du lot.

    Vérifie les collisions AVANT d'appliquer les mises à jour.
    Utilise uniquement des boucles for explicites (pas de compréhensions de liste).

    Args:
        candidates: Liste des documents utilisateur à remplir

    Returns:
        bool: True si tous les matricules sont uniques, False si des doublons sont trouvés
    """
    generated_matricules = {}
    duplicates = []

    for user_doc in candidates:
        user_id = user_doc.get("_id")
        email = user_doc.get("email", "N/A")
        matricule = user_doc.get("matricule")

        if est_champ_vide(matricule):
            new_matricule = generer_matricule_historique(user_id)

            if new_matricule in generated_matricules:
                dup_entry = {
                    "matricule": new_matricule,
                    "emails": [],
                    "ids": []
                }

                prev_info = generated_matricules[new_matricule]
                dup_entry["emails"].append(prev_info["email"])
                dup_entry["ids"].append(prev_info["user_id"])

                dup_entry["emails"].append(email)
                dup_entry["ids"].append(user_id)

                duplicates.append(dup_entry)
            else:
                generated_matricules[new_matricule] = {
                    "email": email,
                    "user_id": user_id
                }

    if duplicates:
        print("\n" + "="*70)
        print("ERREUR: Collisions de matricules détectées dans le lot !")
        print("="*70 + "\n")

        for dup in duplicates:
            print(f"  Matricule '{dup['matricule']}'  sera attribué à :")
            for idx in range(len(dup['emails'])):
                email_val = dup['emails'][idx]
                id_val = dup['ids'][idx]
                print(f"    - {email_val} (_id: {id_val})")

        print("\n ABANDON: Impossible d'appliquer avec des doublons. Aucune modification effectuée.\n")
        return False

    return True


def rattraper_utilisateurs_historiques(dry_run=True):
    """
    Remplit les comptes utilisateur hérités.

    Args:
        dry_run: Si True, affiche uniquement ce qui serait fait.
                 Si False, applique réellement les mises à jour.
    """
    mongo = MongoAccess()
    users_col = mongo.utilisateurs_collection

    if dry_run:
        mode_str = "EXÉCUTION SIMULÉE"
    else:
        mode_str = "APPLICATION (MODIFICATIONS RÉELLES)"

    print(f"\n{'='*70}")
    print(f"Remplissage des comptes utilisateur hérités - {mode_str}")
    print(f"{'='*70}\n")

    candidates = []

    for user_doc in users_col.find({}):
        if est_compte_a_rattraper(user_doc):
            candidates.append(user_doc)

    print(f"{len(candidates)} compte(s) nécessitant un remplissage :\n")

    if not candidates:
        print("  Aucun compte ne nécessite de remplissage.")
        return

    for idx, user_doc in enumerate(candidates, 1):
        user_id = user_doc.get("_id")
        email = user_doc.get("email", "N/A")
        prenom = user_doc.get("prenom")
        nom = user_doc.get("nom")
        matricule = user_doc.get("matricule")

        print(f"  [{idx}] Email: {email}")
        print(f"       _id: {user_id}")
        print(f"       Current: prenom={prenom!r}, nom={nom!r}, matricule={matricule!r}")

        if not est_champ_vide(prenom):
            new_prenom = prenom
        else:
            new_prenom = "À renseigner"

        if not est_champ_vide(nom):
            new_nom = nom
        else:
            new_nom = "À renseigner"

        if not est_champ_vide(matricule):
            new_matricule = matricule
        else:
            new_matricule = generer_matricule_historique(user_id)

        print(f"       Would set: prenom={new_prenom!r}, nom={new_nom!r}, matricule={new_matricule!r}")
        print()

    print(f"Total : {len(candidates)} compte(s) à remplir\n")

    if dry_run:
        print("EXÉCUTION SIMULÉE - Aucune modification effectuée. Exécutez avec --apply pour appliquer les changements.\n")
        return

    print("Validation de l'unicité des matricules dans le lot...")
    if not valider_unicite_matricules_generes(candidates):
        return

    print("Tous les matricules générés sont uniques.\n")

    print("APPLICATION DES MODIFICATIONS...\n")

    updated_count = 0
    for user_doc in candidates:
        user_id = user_doc.get("_id")
        email = user_doc.get("email", "N/A")

        update_dict = {}

        prenom = user_doc.get("prenom")
        if est_champ_vide(prenom):
            update_dict["prenom"] = "À renseigner"

        nom = user_doc.get("nom")
        if est_champ_vide(nom):
            update_dict["nom"] = "À renseigner"

        matricule = user_doc.get("matricule")
        if est_champ_vide(matricule):
            update_dict["matricule"] = generer_matricule_historique(user_id)

        try:
            result = users_col.update_one(
                {"_id": user_id},
                {"$set": update_dict}
            )

            if result.modified_count > 0:
                updated_count += 1
                print(f" Mis à jour {email} ({user_id})")
                print(f" Défini: {update_dict}")
            else:
                print(f" Aucun changement pour {email} ({user_id})")

        except Exception as e:
            print(f"  ERREUR mise à jour {email} ({user_id}): {e}")
            logger.exception("Échec de la mise à jour de l'utilisateur {user_id} : {e}")

    print(f"\nTerminé : {updated_count}/{len(candidates)} compte(s) mis à jour.\n")


if __name__ == "__main__":
    dry = True

    if len(sys.argv) > 1 and sys.argv[1] in ("--apply", "apply"):
        dry = False

    print(f"\nMode : {'EXÉCUTION SIMULÉE' if dry else 'APPLICATION (MODIFICATIONS RÉELLES)'}")

    try:
        rattraper_utilisateurs_historiques(dry_run=dry)
    except Exception as e:
        logger.exception("Erreur du script : {e}")
        print(f"\nERREUR : {e}")
        sys.exit(1)

    print("\nTerminé.\n")
