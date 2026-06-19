from typing import List
from datetime import datetime
from pymongo.results import DeleteResult
import bson

from fastApiProject.app.models.organismes_model import OrganismeUpdate
from fastApiProject.app.connector.connectorBDD import MongoAccess
from fastApiProject.app.crud.base_crud import BaseCRUD


class OrganismeCRUD(BaseCRUD):

    def __init__(self):
        self.db = MongoAccess().organismes_collection

    def _convert_id(self, document: dict) -> dict:
        """Convertit le _id MongoDB en string pour JSON."""
        if document is None:
            return None
        document["_id"] = str(document["_id"])
        return document

    def create_organisme(self, org_data: dict) -> dict:
        document = {
            "nom": org_data["nom"],
            "adresse": org_data["adresse"],
            "ville": org_data["ville"],
            "code_postal": org_data["code_postal"],
            "contact": org_data["contact"],
            "created_at": datetime.now().isoformat()
        }
        inserted = self._insert(document)
        return self._convert_id(inserted)

    def get_organisme(self, org_id: str) -> dict:
        org = self._get_by_id(org_id)
        return self._convert_id(org)

    def get_organisme_by_slug(self, slug: str) -> dict:
        org = self.db.find_one({"nom": slug})
        return self._convert_id(org)

    def get_organisme_for_facture(self, org_id: str) -> dict:
        org = self.db.find_one({"_id": bson.ObjectId(org_id)})
        if not org:
            return None
        return org

    def list_organismes(self) -> List[dict]:
        organismes = self._list()
        result = []
        for org in organismes:
            result.append(self._convert_id(org))
        return result

    def update_organisme(self, org_id: str, update_data: OrganismeUpdate) -> dict:
        fields = {}
        for key, value in update_data.model_dump().items():
            if value is not None:
                fields[key] = value
        updated = self._update(org_id, fields)
        return self._convert_id(updated)

    def delete_organisme(self, org_id: str) -> DeleteResult:
        return self.db.delete_one({"_id": bson.ObjectId(org_id)})
