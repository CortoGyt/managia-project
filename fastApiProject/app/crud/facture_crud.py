from app.crud.base_crud import BaseCRUD
from app.models.facture_model import StatutFacture, TypeDocument
from bson import ObjectId


class FactureCRUD(BaseCRUD):
    """Accès aux données des factures. Aucune règle métier ici : le périmètre, les statuts
    et les calculs vivent dans FactureService.

    Les identifiants d'organisme (emetteur_id, client_id) sont stockés en chaînes.
    Les modifications et suppressions de brouillon filtrent sur le statut dans la requête
    elle-même : si la facture a changé d'état entre la lecture et l'écriture, rien n'est
    modifié et la méthode renvoie False.
    """

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.facture_collection

    def creer_brouillon(self, document: dict) -> dict:
        """Insère un brouillon et lui attache l'_id généré."""
        return self._inserer(document)

    def assurer_index_consommation(self) -> None:
        """Crée (si absent) l'index qui interdit deux factures de consommation pour le même émetteur,
        le même client et la même période. Sans effet si l'index existe déjà."""
        self.db.create_index(
            [("emetteur_id", 1), ("client_id", 1), ("periode_facturation", 1)],
            unique=True,
            partialFilterExpression={"source": "consommation"},
            name="facture_consommation_unique",
        )

    def obtenir_facture_consommation(self, emetteur_id: str, client_id: str, periode: str) -> dict | None:
        """Facture de consommation déjà créée (brouillon ou émise) pour cet émetteur, ce client et cette période."""
        return self.db.find_one(
            {
                "source": "consommation",
                "emetteur_id": emetteur_id,
                "client_id": client_id,
                "periode_facturation": periode,
            }
        )

    def obtenir_facture(self, facture_oid: ObjectId, session=None) -> dict | None:
        """Renvoie une facture par son _id (ObjectId), ou None.

        Avec une session, la lecture se fait dans la transaction en cours.
        """
        return self.db.find_one({"_id": facture_oid}, session=session)

    def lister_factures(self, query: dict, skip: int = 0, limit: int = 50) -> list:
        """Renvoie les factures correspondant à la requête, les plus récentes d'abord."""
        curseur = self.db.find(query).sort("created_at", -1).skip(skip).limit(limit)
        return list(curseur)

    def totaux_avoirs_emis(self, facture_origine_id: str, session=None) -> tuple[int, int]:
        """Totaux HT et TTC (centimes) des avoirs déjà émis sur une facture ; les brouillons ne comptent pas.

        Avec une session, la lecture se fait dans la transaction en cours.
        """
        curseur = self.db.find(
            {
                "type": TypeDocument.AVOIR.value,
                "facture_origine_id": facture_origine_id,
                "statut": {"$in": [StatutFacture.EMISE.value, StatutFacture.PAYEE.value]},
            },
            {"total_ht_cents": 1, "total_ttc_cents": 1},
            session=session,
        )
        total_ht = 0
        total_ttc = 0
        for avoir in curseur:
            total_ht += avoir.get("total_ht_cents", 0)
            total_ttc += avoir.get("total_ttc_cents", 0)
        return total_ht, total_ttc

    def mettre_a_jour_brouillon(self, facture_oid: ObjectId, champs: dict) -> bool:
        """Applique un $set uniquement si la facture est encore un brouillon.

        Renvoie True si la facture a été trouvée à l'état de brouillon.
        """
        resultat = self.db.update_one(
            {"_id": facture_oid, "statut": StatutFacture.BROUILLON.value},
            {"$set": champs},
        )
        return resultat.matched_count == 1

    def supprimer_brouillon(self, facture_oid: ObjectId) -> bool:
        """Supprime la facture uniquement si c'est encore un brouillon."""
        resultat = self.db.delete_one(
            {"_id": facture_oid, "statut": StatutFacture.BROUILLON.value}
        )
        return resultat.deleted_count == 1

    def emettre_brouillon(self, facture_oid: ObjectId, champs: dict, session=None) -> bool:
        """Passe un brouillon à l'état émis ($set des champs d'émission), dans la transaction
        de la session. Ne s'applique que si la facture est encore un brouillon.

        Renvoie True si la facture a été trouvée à l'état de brouillon.
        """
        resultat = self.db.update_one(
            {"_id": facture_oid, "statut": StatutFacture.BROUILLON.value},
            {"$set": champs},
            session=session,
        )
        return resultat.matched_count == 1

    def marquer_payee(self, facture_oid: ObjectId, champs: dict) -> bool:
        """Passe une facture émise à l'état payée. Ne s'applique que si elle est encore à
        l'état émise : le marquage payée est définitif, sans transition retour.

        Renvoie True si la facture a été trouvée à l'état émise.
        """
        resultat = self.db.update_one(
            {"_id": facture_oid, "statut": StatutFacture.EMISE.value},
            {"$set": champs},
        )
        return resultat.matched_count == 1

    def attacher_pdf(self, facture_oid: ObjectId, champs: dict) -> bool:
        """Rattache le PDF archivé à une facture émise, UNE seule fois.

        Ne s'applique que si la facture n'est pas un brouillon et n'a pas encore de PDF : si deux
        générations se font concurrence, une seule gagne. Renvoie True pour la gagnante.
        """
        resultat = self.db.update_one(
            {
                "_id": facture_oid,
                "statut": {"$ne": StatutFacture.BROUILLON.value},
                "pdf_file_id": {"$exists": False},
            },
            {"$set": champs},
        )
        return resultat.matched_count == 1

    def compter_par_organisme(self, organisme_id: str) -> dict:
        """Compte les factures qui référencent un organisme, comme émetteur ou comme client.

        Renvoie {"brouillons": n, "emises": m} : "emises" regroupe tout ce qui n'est pas un brouillon
        (émise, payée, annulée), c'est-à-dire les factures qui doivent être conservées.
        """
        reference = {"$or": [{"emetteur_id": organisme_id}, {"client_id": organisme_id}]}
        brouillons = self.db.count_documents(
            {"$and": [reference, {"statut": StatutFacture.BROUILLON.value}]}
        )
        emises = self.db.count_documents(
            {"$and": [reference, {"statut": {"$ne": StatutFacture.BROUILLON.value}}]}
        )
        return {"brouillons": brouillons, "emises": emises}
