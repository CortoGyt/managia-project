from datetime import datetime, timezone

from app.crud.base_crud import BaseCRUD
from app.models.consommation_model import StatutConsommation, StatutCout
from pymongo.errors import DuplicateKeyError


class ConsommationCRUD(BaseCRUD):
    """Accès aux données du registre de consommation. Aucune règle métier ici : les plafonds, les
    conversions de devise et la facturation vivent dans les services.

    Les identifiants d'organisme sont stockés en chaînes. Les coûts sont des entiers en micro-dollars.
    """

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.consommation_collection

    def ajouter(self, document: dict) -> tuple[dict, bool]:
        """Écrit une ligne du registre de façon idempotente sur request_id.

        Renvoie (ligne, cree). Si une ligne avec le même request_id existe déjà, rien n'est écrit et
        la ligne existante est renvoyée avec cree = False.
        """
        try:
            return self._inserer(document), True
        except DuplicateKeyError:
            existante = self.db.find_one({"request_id": document["request_id"]})
            return existante, False

    def obtenir_par_request_id(self, request_id: str) -> dict | None:
        """Renvoie la ligne portant cette clé d'idempotence, ou None."""
        return self.db.find_one({"request_id": request_id})

    def totaux_organisme(self, organism_id: str, debut: datetime, fin: datetime) -> dict:
        """Totaux de l'organisme pour la période [debut, fin)."""
        return self._totaux({"organism_id": organism_id}, debut, fin)

    def totaux_utilisateur(self, user_email: str, debut: datetime, fin: datetime) -> dict:
        """Totaux de l'utilisateur pour la période [debut, fin)."""
        return self._totaux({"user_email": user_email}, debut, fin)

    def lister(self, filtre: dict, limite: int | None = None) -> list[dict]:
        """Lignes qui correspondent au filtre, de la plus récente à la plus ancienne (au plus `limite` lignes).

        Un filtre vide renvoie tout le registre : l'appelant décide du périmètre.
        """
        curseur = self.db.find(filtre).sort("created_at", -1)
        if limite:
            curseur = curseur.limit(limite)
        return list(curseur)

    def organismes(self, filtre: dict) -> list:
        """Identifiants d'organisme distincts des lignes qui correspondent au filtre."""
        return self.db.distinct("organism_id", filtre)

    def agreger(self, pipeline: list[dict]) -> list[dict]:
        """Exécute un pipeline d'agrégation sur le registre."""
        return list(self.db.aggregate(pipeline))

    def agreger_pour_facturation(self, debut: datetime, fin: datetime) -> list[dict]:
        """Lignes finalisées de la période [debut, fin), regroupées par organisme, type et modèle.

        Chaque élément : organism_id, type, modelused, appels, tokens_in, tokens_out, cost_usd_micros et
        lignes_sans_cout (appels dont le fournisseur n'a pas renvoyé de coût : comptés, mais à 0 dans la somme).
        Les lignes sans organisme (SuperAdmin sans organisme) ne sont facturées à personne et sont exclues.
        """
        pipeline = [
            {
                "$match": {
                    "statut": StatutConsommation.FINALISEE.value,
                    "finalisee_at": {"$gte": debut, "$lt": fin},
                    "organism_id": {"$ne": None},
                }
            },
            {
                "$group": {
                    "_id": {"organism_id": "$organism_id", "type": "$type", "modelused": "$modelused"},
                    "appels": {"$sum": 1},
                    "tokens_in": {"$sum": {"$ifNull": ["$tokens_in", 0]}},
                    "tokens_out": {"$sum": {"$ifNull": ["$tokens_out", 0]}},
                    "cost_usd_micros": {"$sum": {"$ifNull": ["$cost_usd_micros", 0]}},
                    "lignes_sans_cout": {
                        "$sum": {"$cond": [{"$eq": ["$cout_statut", StatutCout.MANQUANT.value]}, 1, 0]}
                    },
                }
            },
        ]
        resultat = []
        for groupe in self.db.aggregate(pipeline):
            identifiant = groupe["_id"]
            resultat.append(
                {
                    "organism_id": identifiant["organism_id"],
                    "type": identifiant["type"],
                    "modelused": identifiant["modelused"],
                    "appels": int(groupe["appels"]),
                    "tokens_in": int(groupe["tokens_in"]),
                    "tokens_out": int(groupe["tokens_out"]),
                    "cost_usd_micros": int(groupe["cost_usd_micros"]),
                    "lignes_sans_cout": int(groupe["lignes_sans_cout"]),
                }
            )
        return resultat

    def reservations_ouvertes_par_organisme(self, fin: datetime) -> dict:
        """Nombre de réservations encore ouvertes créées avant `fin`, par organisme.

        Une réservation ouverte n'est pas facturée : elle le sera le mois où elle sera réglée.
        """
        pipeline = [
            {
                "$match": {
                    "statut": StatutConsommation.RESERVEE.value,
                    "created_at": {"$lt": fin},
                    "organism_id": {"$ne": None},
                }
            },
            {"$group": {"_id": "$organism_id", "nombre": {"$sum": 1}}},
        ]
        resultat = {}
        for groupe in self.db.aggregate(pipeline):
            resultat[groupe["_id"]] = int(groupe["nombre"])
        return resultat

    def finaliser(self, request_id: str, cost_usd_micros: int | None, cout_statut: StatutCout) -> bool:
        """Règle la réservation d'une vidéo : la ligne passe à finalisée avec le coût réel (ou manquant).

        Un seul règlement possible : la mise à jour ne s'applique qu'à une ligne encore réservée.
        Renvoie True si la ligne vient d'être finalisée, False si elle n'existe pas ou n'est plus réservée.
        """
        resultat = self.db.update_one(
            {"request_id": request_id, "statut": StatutConsommation.RESERVEE.value},
            {
                "$set": {
                    "statut": StatutConsommation.FINALISEE.value,
                    "cout_statut": cout_statut.value,
                    "cost_usd_micros": cost_usd_micros,
                    "finalisee_at": datetime.now(timezone.utc),
                }
            },
        )
        return resultat.modified_count == 1

    def liberer(self, request_id: str) -> bool:
        """Libère la réservation d'une vidéo en échec : plus rien n'est compté ni facturé.

        Même règle que finaliser : une seule fois, et seulement sur une ligne encore réservée.
        """
        resultat = self.db.update_one(
            {"request_id": request_id, "statut": StatutConsommation.RESERVEE.value},
            {
                "$set": {
                    "statut": StatutConsommation.LIBEREE.value,
                    "liberee_at": datetime.now(timezone.utc),
                }
            },
        )
        return resultat.modified_count == 1

    def reservations_ouvertes_avant(self, limite: datetime) -> list[dict]:
        """Réservations encore ouvertes créées avant la limite, de la plus ancienne à la plus récente."""
        curseur = self.db.find(
            {"statut": StatutConsommation.RESERVEE.value, "created_at": {"$lt": limite}}
        ).sort("created_at", 1)
        return list(curseur)

    def engage_micros_organisme(self, organism_id: str, debut: datetime, fin: datetime) -> int:
        """Argent engagé par l'organisme sur [debut, fin) : lignes finalisées plus réservations ouvertes."""
        return self._engage({"organism_id": organism_id}, debut, fin)

    def engage_micros_utilisateur(self, user_email: str, debut: datetime, fin: datetime) -> int:
        """Argent engagé par l'utilisateur sur [debut, fin) : lignes finalisées plus réservations ouvertes."""
        return self._engage({"user_email": user_email}, debut, fin)

    def _engage(self, filtre: dict, debut: datetime, fin: datetime) -> int:
        """Version légère de _totaux pour le contrôle de plafond, appelé à chaque requête : deux sommes,
        sans le comptage des lignes au coût manquant."""
        totaux = self._totaux_sommes(filtre, debut, fin)
        return totaux["finalise_micros"] + totaux["reserve_micros"]

    def _totaux_sommes(self, filtre: dict, debut: datetime, fin: datetime) -> dict:
        finalise = self._somme(
            {
                **filtre,
                "statut": StatutConsommation.FINALISEE.value,
                "finalisee_at": {"$gte": debut, "$lt": fin},
            },
            "$cost_usd_micros",
        )
        reserve = self._somme(
            {
                **filtre,
                "statut": StatutConsommation.RESERVEE.value,
                "created_at": {"$lt": fin},
            },
            "$reserved_usd_micros",
        )
        return {"finalise_micros": finalise, "reserve_micros": reserve}

    def _totaux(self, filtre: dict, debut: datetime, fin: datetime) -> dict:
        """Calcule les totaux d'un périmètre (organisme ou utilisateur) pour la période [debut, fin).

        - finalise_micros : somme des lignes finalisées dont la date de finalisation est dans la période ;
        - reserve_micros : somme des réservations encore ouvertes créées avant la fin de la période, sans
          borne basse (une réservation ouverte engage de l'argent tant qu'elle n'est pas réglée) ;
        - lignes_sans_cout : nombre de lignes finalisées de la période dont le coût est manquant.
        """
        sommes = self._totaux_sommes(filtre, debut, fin)
        lignes_sans_cout = self.db.count_documents(
            {
                **filtre,
                "statut": StatutConsommation.FINALISEE.value,
                "cout_statut": StatutCout.MANQUANT.value,
                "finalisee_at": {"$gte": debut, "$lt": fin},
            }
        )
        return {
            "finalise_micros": sommes["finalise_micros"],
            "reserve_micros": sommes["reserve_micros"],
            "lignes_sans_cout": lignes_sans_cout,
        }

    def _somme(self, filtre: dict, champ: str) -> int:
        """Somme d'un champ entier sur les lignes qui correspondent au filtre (0 si aucune)."""
        resultat = list(
            self.db.aggregate(
                [
                    {"$match": filtre},
                    {"$group": {"_id": None, "total": {"$sum": {"$ifNull": [champ, 0]}}}},
                ]
            )
        )
        if not resultat:
            return 0
        return int(resultat[0]["total"])
