from datetime import datetime, timezone

import bson
from app.crud.base_crud import BaseCRUD
from app.models.infos_legales_model import CHAMPS_INFOS_LEGALES
from app.models.organismes_model import OrganismeUpdate
from bson.errors import InvalidId
from pymongo import ReturnDocument
from pymongo.results import DeleteResult


class OrganismeCRUD(BaseCRUD):

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.organismes_collection

    def _convertir_id(self, document: dict) -> dict:
        """Convertit le _id MongoDB en string pour JSON."""
        if document is None:
            return None
        document["_id"] = str(document["_id"])
        return document

    def creer_organisme(self, org_data: dict) -> dict:
        document = {
            "nom": org_data["nom"],
            "adresse": org_data["adresse"],
            "ville": org_data["ville"],
            "code_postal": org_data["code_postal"],
            "contact": org_data["contact"],
            "org_code": org_data["org_code"],
            "created_at": datetime.now(timezone.utc)
        }

        # Copie les champs infos légales si présents et non None
        for champ in CHAMPS_INFOS_LEGALES:
            valeur = org_data.get(champ)
            if valeur is not None:
                document[champ] = valeur

        # Défaut pays = FR si absent
        if "pays" not in document:
            document["pays"] = "FR"

        inserted = self._inserer(document)
        return self._convertir_id(inserted)

    def obtenir_organisme(self, org_id: str) -> dict:
        org = self._obtenir_par_id(org_id)
        return self._convertir_id(org)

    def lister_organismes(self) -> list[dict]:
        organismes = self._lister()
        result = []
        for org in organismes:
            result.append(self._convertir_id(org))
        return result

    def ajouter_admin(self, org_id: str, admin_id: str) -> dict:
        """Ajoute un administrateur sans réécrire la liste ; le désigne principal s'il n'y en a pas encore."""
        oid = self._vers_object_id(org_id)
        self.db.update_one({"_id": oid}, {"$addToSet": {"admin_ids": admin_id}})
        self.db.update_one(
            {"_id": oid, "primary_admin_id": {"$in": [None, ""]}},
            {"$set": {"primary_admin_id": admin_id}},
        )
        return self._convertir_id(self._obtenir_par_id(org_id))

    def retirer_admin(self, org_id: str, admin_id: str) -> dict | None:
        """Retire un administrateur en une écriture, sauf s'il est le dernier ; renvoie None si le retrait est refusé.

        Si c'était l'administrateur principal, le premier administrateur restant le devient.
        """
        oid = self._vers_object_id(org_id)
        apres = self.db.find_one_and_update(
            {"_id": oid, "admin_ids": admin_id, "admin_ids.1": {"$exists": True}},
            {"$pull": {"admin_ids": admin_id}},
            return_document=ReturnDocument.AFTER,
        )
        if apres is None:
            return None
        self.db.update_one(
            {"_id": oid, "primary_admin_id": admin_id},
            {"$set": {"primary_admin_id": apres["admin_ids"][0]}},
        )
        return self._convertir_id(self._obtenir_par_id(org_id))

    def org_code_existe(self, org_code: str, exclure_id: str | None = None) -> bool:
        """Indique si un autre organisme porte déjà cet org_code (comparaison exacte, comme l'index unique)."""
        requete = {"org_code": org_code}
        if exclure_id is not None:
            requete["_id"] = {"$ne": self._vers_object_id(exclure_id)}
        return self.db.find_one(requete, {"_id": 1}) is not None

    def mettre_a_jour_organisme(self, org_id: str, update_data: OrganismeUpdate) -> dict:
        fields = {}
        for key, value in update_data.model_dump().items():
            if value is not None:
                fields[key] = value
        updated = self._mettre_a_jour(org_id, fields)
        return self._convertir_id(updated)

    def compter_dependances(self, org_id: str) -> dict:
        """Compte ce qui est encore rattaché à un organisme : utilisateurs, groupes et sessions.

        Les comptes Admin sont exclus des utilisateurs : l'administrateur d'un organisme ne peut pas
        être supprimé tant qu'il est le dernier (protection du dernier admin), le compter bloquerait
        donc à vie la suppression d'un organisme qui ne contient que son administrateur.
        L'identifiant est comparé sous forme de chaîne et d'ObjectId, car les deux formes coexistent en base.
        """
        identifiants = [org_id]
        try:
            identifiants.append(bson.ObjectId(org_id))
        except InvalidId:
            pass

        utilisateurs = self.mongo_access.utilisateurs_collection.count_documents(
            {"organism_id": {"$in": identifiants}, "roles": {"$ne": "Admin"}}
        )
        groupes = self.mongo_access.groupe_collection.count_documents({"organism_id": {"$in": identifiants}})
        sessions = self.mongo_access.sessions_collection.count_documents({"organization_id": {"$in": identifiants}})
        return {"utilisateurs": utilisateurs, "groupes": groupes, "sessions": sessions}

    def supprimer_organisme(self, org_id: str) -> DeleteResult:
        return self.db.delete_one({"_id": bson.ObjectId(org_id)})
