from typing import List
from datetime import datetime
from pymongo.results import DeleteResult
import bson

from app.models.organismes_model import OrganismeUpdate  # modèle Pydantic pour update
from app.connector.connectorBDD import MongoAccess


class OrganismeCRUD:
    """
    Classe pour gérer les opérations CRUD sur les organismes.
    """

    def __init__(self):
        """
        Initialise la connexion à la collection MongoDB pour les organismes.
        """
        self.db = MongoAccess().organismes_collection  # Assure-toi que MongoAccess a cette collection

    def _convert_id(self, document: dict) -> dict:
        """Convertit le _id MongoDB en string pour JSON."""
        if document is None:
            return None
        document["_id"] = str(document["_id"])
        return document

    def create_organisme(self, org_data: dict) -> dict:
        """
        Crée un organisme dans la base de données.

        Args:
            org_data (dict): Contient nom, adresse, ville, code_postal, contact.

        Returns:
            dict: Détails de l'organisme créé.
        """
        document = {
            "nom": org_data["nom"],
            "adresse": org_data["adresse"],
            "ville": org_data["ville"],
            "code_postal": org_data["code_postal"],
            "contact": org_data["contact"],
            "created_at": datetime.now().isoformat()
        }

        result = self.db.insert_one(document)
        document["_id"] = result.inserted_id
        return self._convert_id(document)

    def get_organisme(self, org_id: str) -> dict:
        """
        Récupère un organisme par son ID.

        Args:
            org_id (str): ID de l'organisme.

        Returns:
            dict: Organisme trouvé.
        """
        org = self.db.find_one({"_id": bson.ObjectId(org_id)})
        return self._convert_id(org)
    
    def get_organisme_by_slug(self, slug: str) -> dict:
        """
        Récupère un organisme depuis son nom ou slug.
        """
        org = self.db.find_one({"nom": slug})
        return self._convert_id(org)

    def get_organisme_for_facture(self, org_id: str) -> dict:
        """
        Récupère un organisme complet pour une facture.
        """
        org = self.db.find_one({"_id": bson.ObjectId(org_id)})
        if not org:
            return None
        return org  # retourne le document complet



    def list_organismes(self) -> List[dict]:
        """Retourne tous les organismes."""
        organismes = list(self.db.find())
        return [self._convert_id(org) for org in organismes]

    def update_organisme(self, org_id: str, update_data: OrganismeUpdate) -> dict:
        """
        Met à jour un organisme.

        Args:
            org_id (str): ID de l'organisme.
            update_data (OrganismeUpdate): Champs à mettre à jour.

        Returns:
            dict: Organisme mis à jour.
        """
        updated_data = {k: v for k, v in update_data.model_dump().items() if v is not None}
        if updated_data:
            self.db.update_one({"_id": bson.ObjectId(org_id)}, {"$set": updated_data})
        return self.get_organisme(org_id)

    def delete_organisme(self, org_id: str) -> DeleteResult:
        """
        Supprime un organisme par son ID.

        Args:
            org_id (str): ID de l'organisme.

        Returns:
            DeleteResult: Résultat de la suppression.
        """
        return self.db.delete_one({"_id": bson.ObjectId(org_id)})
