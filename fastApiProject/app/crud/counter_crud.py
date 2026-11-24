from app.crud.base_crud import BaseCRUD
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

NB_TENTATIVES_MAX = 5


class CounterCRUD(BaseCRUD):
    """Compteurs atomiques, un document par séquence : {"_id": "facture-2026", "seq": 12}.

    L'incrément est un $inc exécuté côté serveur par find_one_and_update : deux appels
    simultanés ne peuvent jamais recevoir la même valeur. Si on passe une session,
    l'incrément participe à la transaction : une transaction annulée ne consomme
    aucun numéro, ce qui garantit une séquence continue, sans trou.
    """

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.compteurs_collection

    def _assurer_compteur(self, cle: str) -> None:
        """Crée le compteur à 0 s'il n'existe pas, HORS transaction.

        Deux créations simultanées du même compteur font échouer l'une d'elles avec
        DuplicateKeyError : on réessaie, le document existe alors et la mise à jour
        ne change rien.
        """
        for tentative in range(NB_TENTATIVES_MAX):
            try:
                self.db.update_one({"_id": cle}, {"$setOnInsert": {"seq": 0}}, upsert=True)
                return
            except DuplicateKeyError:
                if tentative == NB_TENTATIVES_MAX - 1:
                    raise

    def assurer_existence(self, cle: str) -> None:
        """Crée le compteur à 0 s'il n'existe pas, HORS transaction.

        À appeler AVANT de démarrer une transaction qui utilisera ce compteur. Une transaction
        lit un instantané de la base pris à sa première opération : un compteur créé après
        cet instantané reste invisible à l'intérieur de la transaction.
        """
        self._assurer_compteur(cle)

    def obtenir_valeur_suivante(self, cle: str, session=None) -> int:
        """Incrémente le compteur de façon atomique et renvoie la nouvelle valeur (1, 2, 3...)."""
        self._assurer_compteur(cle)
        document = self.db.find_one_and_update(
            {"_id": cle},
            {"$inc": {"seq": 1}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if document is None:
            raise LookupError(f"Compteur introuvable : {cle}")
        return document["seq"]

    def obtenir_valeur(self, cle: str) -> int:
        """Valeur courante du compteur (0 s'il n'existe pas encore). Lecture seule."""
        document = self.db.find_one({"_id": cle})
        if document is None:
            return 0
        return document["seq"]

    def aligner_sur_minimum(self, cle: str, valeur_minimale: int) -> int:
        """Remonte le compteur à au moins valeur_minimale, sans jamais le diminuer.

        Sert à repartir après le plus grand numéro déjà utilisé (données existantes).
        Renvoie la valeur du compteur après l'opération.
        """
        if valeur_minimale < 0:
            raise ValueError("La valeur minimale ne peut pas être négative")
        self._assurer_compteur(cle)
        self.db.update_one({"_id": cle}, {"$max": {"seq": valeur_minimale}})
        return self.obtenir_valeur(cle)
