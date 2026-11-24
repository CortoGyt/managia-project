import json
import os

# Utilise un chemin absolu basé sur l'emplacement du module, pas relatif au répertoire
ROLES_FILEPATH = os.path.join(os.path.dirname(__file__), 'auth_roles.json')


def charger_roles(filepath: str) -> list:
    """
    Charge les rôles à partir d'un fichier JSON.

    Args:
        filepath (str): Le chemin du fichier JSON contenant les rôles.

    Returns:
        list: La liste des rôles.
    """
    with open(filepath, 'r') as file:
        data = json.load(file)
        return data.get("roles", [])


def obtenir_role_par_defaut(filepath: str) -> str:
    """
    Récupère le rôle par défaut à partir d'un fichier JSON.

    Args:
        filepath (str): Le chemin du fichier JSON contenant les rôles.

    Returns:
        str: Le rôle par défaut.
    """
    roles = charger_roles(filepath)
    default_role = "Formé"
    if default_role not in roles:
        raise ValueError(f"Le rôle par défaut '{default_role}' n'est pas défini dans les rôles disponibles.")
    return default_role
