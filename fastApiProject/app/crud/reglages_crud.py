from datetime import datetime, timezone

from app.crud.base_crud import BaseCRUD
from app.models.reglages_model import ID_DOCUMENT_GLOBAL, id_document_organisme
from app.utils.id_utils import vers_object_id
from pymongo import ReturnDocument


class ReglagesCRUD(BaseCRUD):
    """Accès aux réglages de consommation (collection reglages_db).

    Un document global (_id "global") et, facultativement, un document par organisme (_id "organisme:<id>").
    Aucune règle métier ici : valeurs par défaut et héritage sont gérés par le service.
    """

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.reglages_collection

    def obtenir_globaux(self) -> dict | None:
        return self.db.find_one({"_id": ID_DOCUMENT_GLOBAL})

    def obtenir_document(self, id_document: str) -> dict | None:
        return self.db.find_one({"_id": id_document})

    def obtenir_organisme(self, organism_id: str) -> dict | None:
        return self.db.find_one({"_id": id_document_organisme(organism_id)})

    def modifier(self, id_document: str, a_definir: dict, a_retirer: list[str], par: str) -> dict:
        """Applique la modification en une seule opération, en créant le document s'il n'existe pas."""
        maintenant = datetime.now(timezone.utc)
        champs_definis = dict(a_definir)
        champs_definis["updated_at"] = maintenant
        champs_definis["updated_by"] = par
        operation = {"$set": champs_definis, "$setOnInsert": {"created_at": maintenant}}
        if a_retirer:
            champs_retires = {}
            for champ in a_retirer:
                champs_retires[champ] = ""
            operation["$unset"] = champs_retires
        return self.db.find_one_and_update(
            {"_id": id_document},
            operation,
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )

    def organisme_existe(self, organism_id: str) -> bool:
        return self.mongo_access.organismes_collection.count_documents(
            {"_id": vers_object_id(organism_id)}, limit=1
        ) > 0
