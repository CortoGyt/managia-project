from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from app.crud.base_crud import BaseCRUD
from app.crud.consommation_crud import ConsommationCRUD
from app.models.consommation_model import (
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.models.reglages_model import ReglagesEffectifs
from app.services.reglages_service import ReglagesService
from app.utils.groupes_utils import filtre_groupes_du_formateur
from app.utils.monnaie_utils import (
    MICROS_PAR_UNITE,
    POINTS_DE_BASE_PAR_UNITE,
    prix_en_micro_euros,
)
from bson import Decimal128, ObjectId
from bson.errors import InvalidId

LIBELLES_TYPE = {
    TypeConsommation.TEXT.value: "Texte",
    TypeConsommation.IMAGE.value: "Image",
    TypeConsommation.VIDEO.value: "Vidéo",
    TypeConsommation.COMPARISON.value: "Comparaison",
}

# Lignes affichées dans l'historique de la page de consommation (les plus récentes) ; totaux et résumé par
# modèle portent toujours sur toute la période
LIMITE_DETAILS = 200

# Filtre du registre qui ne correspond à aucune ligne : périmètre vide ou accès refusé.
# Une liste d'e-mails vide ne doit jamais devenir un filtre vide, qui renverrait toute la consommation.
FILTRE_AUCUNE_LIGNE = {"user_email": {"$in": []}}


def cout_ligne_usd_micros(ligne: dict[str, Any]) -> int:
    """Montant du registre compté pour une ligne, en micro-dollars.

    Une ligne finalisée compte son coût (0 s'il est manquant), une réservation ouverte son estimation, une
    réservation libérée (vidéo en échec) rien.
    """
    statut = ligne.get("statut")
    if statut == StatutConsommation.FINALISEE.value:
        return ligne.get("cost_usd_micros") or 0
    if statut == StatutConsommation.RESERVEE.value:
        return ligne.get("reserved_usd_micros") or 0
    return 0


def detail_ligne(ligne: dict[str, Any]) -> str:
    """Libellé affiché dans l'historique à la place du contenu de la requête, que le registre ne garde pas."""
    libelle = LIBELLES_TYPE.get(ligne.get("type"), ligne.get("type", ""))
    statut = ligne.get("statut")
    if statut == StatutConsommation.RESERVEE.value:
        return f"{libelle} en cours (montant estimé)"
    if statut == StatutConsommation.LIBEREE.value:
        return f"{libelle} échouée (non facturée)"
    if ligne.get("cout_statut") == StatutCout.MANQUANT.value:
        return f"{libelle} (coût non renvoyé par le fournisseur)"
    return libelle


def vers_object_ids(identifiants: list) -> list:
    """Convertit des identifiants texte en ObjectId quand c'est possible ; les autres restent des chaînes."""
    resultat = []
    for identifiant in identifiants:
        try:
            resultat.append(ObjectId(identifiant))
        except (TypeError, ValueError, InvalidId):
            resultat.append(identifiant)
    return resultat


class UsageCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.db # Accès à la database globale
        self.registre = ConsommationCRUD()
        self.reglages = ReglagesService()

    def _obtenir_utilisateurs_par_groupe(self, group_id: str) -> list[str]:
        """Récupère tous les emails des utilisateurs d'un groupe donné."""
        # Les _id de groupes sont des ObjectId en base ; les tests ou anciennes données peuvent en avoir en chaîne
        group = self.db.group_db.find_one({"_id": {"$in": vers_object_ids([str(group_id)]) + [str(group_id)]}})
        if not group:
            return []

        member_ids = group.get("membres", [])
        if not member_ids:
            return []

        # Les ID des membres sont stockés sous forme de chaînes ; users_db les référence en ObjectId
        users = self.db.users_db.find(
            {"_id": {"$in": vers_object_ids(member_ids)}},
            {"email": 1}
        )
        result = []
        for user in users:
            result.append(user["email"])
        return result

    def _groupes_du_formateur(self, email: str) -> list[dict]:
        """Groupes du Formateur (membre ou formateur d'une session), limités à son organisme.

        C'est la même règle que la visibilité des groupes et des utilisateurs (obtenir_utilisateurs_accessibles).
        Sans compte trouvé ou sans organisme, aucun groupe : un périmètre qu'on ne sait pas borner reste vide.
        """
        utilisateur = self.db.users_db.find_one({"email": email}, {"_id": 1, "organism_id": 1})
        if not utilisateur or not utilisateur.get("organism_id"):
            return []
        organisme = str(utilisateur["organism_id"])
        groupes = []
        filtre = filtre_groupes_du_formateur(self.db.sessions_db, str(utilisateur["_id"]))
        for groupe in self.db.group_db.find(filtre):
            if str(groupe.get("organism_id")) == organisme:
                groupes.append(groupe)
        return groupes

    def _perimetre_formateur(self, email: str) -> dict:
        """Périmètre de consommation d'un Formateur : lui-même et les membres de ses groupes.

        Les Admin et SuperAdmin membres d'un groupe n'en font pas partie (comme dans obtenir_utilisateurs_accessibles),
        et tout utilisateur d'un autre organisme est écarté. Renvoie {"emails": [...], "groupes": [...]}
        avec, pour chaque e-mail, l'ensemble de ses groupes dans "groupes_par_email".
        """
        groupes = self._groupes_du_formateur(email)
        emails = [email]
        groupes_par_email = {email: []}
        if not groupes:
            return {"emails": emails, "groupes": groupes, "groupes_par_email": groupes_par_email}

        utilisateur = self.db.users_db.find_one({"email": email}, {"organism_id": 1})
        organisme = str(utilisateur.get("organism_id"))

        groupes_par_membre = {}
        for groupe in groupes:
            for membre in groupe.get("membres", []):
                if membre not in groupes_par_membre:
                    groupes_par_membre[membre] = []
                groupes_par_membre[membre].append(str(groupe["_id"]))

        membres = self.db.users_db.find(
            {"_id": {"$in": vers_object_ids(list(groupes_par_membre.keys()))}},
            {"email": 1, "roles": 1, "organism_id": 1},
        )
        for membre in membres:
            roles = membre.get("roles", [])
            if "SuperAdmin" in roles or "Admin" in roles:
                continue
            if str(membre.get("organism_id")) != organisme:
                continue
            adresse = membre["email"]
            identifiants_groupes = groupes_par_membre.get(str(membre["_id"]), [])
            if adresse == email:
                groupes_par_email[email] = identifiants_groupes
                continue
            emails.append(adresse)
            groupes_par_email[adresse] = identifiants_groupes
        return {"emails": emails, "groupes": groupes, "groupes_par_email": groupes_par_email}

    def _ligne_vers_item(self, ligne: dict[str, Any], reglages: ReglagesEffectifs) -> dict[str, Any]:
        """Formate une ligne du registre pour l'affichage. Le coût est le prix facturé en euros : coût du
        fournisseur converti avec le taux et la marge de l'organisme de la ligne."""
        prix_micros = prix_en_micro_euros(cout_ligne_usd_micros(ligne), reglages.taux_usd_eur_micros, reglages.marge_bp)
        tokens_in = ligne.get("tokens_in", 0)
        tokens_out = ligne.get("tokens_out", 0)
        type_ligne = ligne.get("type")
        return {
            "id": str(ligne["_id"]),
            # Une comparaison est faite de deux appels texte : elle s'affiche comme du texte
            "type": "text" if type_ligne == TypeConsommation.COMPARISON.value else type_ligne,
            "source": type_ligne,
            "user_email": ligne.get("user_email", "unknown"),
            "modelused": ligne.get("modelused", "unknown"),
            "detail": detail_ligne(ligne),
            "statut": ligne.get("statut"),
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "total_tokens": tokens_in + tokens_out,
            "cost": prix_micros / MICROS_PAR_UNITE,
            "created_at": ligne.get("created_at"),
        }

    @staticmethod
    def _bornes_du_mois(mois: str | None) -> tuple[datetime | None, datetime | None]:
        """Bornes [1er du mois, 1er du mois suivant) en UTC pour un mois 'AAAA-MM' ; (None, None) sans mois."""
        if not mois:
            return None, None
        annee_texte, numero_texte = mois.split("-")
        annee = int(annee_texte)
        numero = int(numero_texte)
        debut = datetime(annee, numero, 1, tzinfo=timezone.utc)
        fin = datetime(annee + (numero == 12), numero % 12 + 1, 1, tzinfo=timezone.utc)
        return debut, fin

    @staticmethod
    def _requete_registre(
        user_emails: list[str],
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        filtre_registre: dict | None = None,
    ) -> dict:
        """Filtre du registre : périmètre (liste d'e-mails, ou filtre du registre à la place) et période [début, fin).

        Une liste d'e-mails vide ne correspond à aucune ligne.
        """
        if filtre_registre is None:
            filtre_registre = {"user_email": {"$in": list(user_emails)}}
        requete = dict(filtre_registre)

        if period_start or period_end:
            bornes = {}
            if period_start:
                bornes["$gte"] = period_start
            if period_end:
                bornes["$lt"] = period_end
            requete["created_at"] = bornes
        return requete

    def _obtenir_usage_combine(
        self,
        user_emails: list[str],
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        filtre_registre: dict | None = None,
        limite: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        Lit le détail de la consommation dans le registre, de la plus récente à la plus ancienne.

        Le périmètre est donné soit par une liste d'e-mails, soit par un filtre du registre (organisme, ou
        filtre vide pour tout le registre). Une liste d'e-mails vide ne renvoie rien. La page de consommation
        n'en lit que les `LIMITE_DETAILS` plus récentes ; ses totaux viennent de `_totaux_et_resume`.

        Args:
            user_emails: E-mails des utilisateurs à inclure (ignorée si filtre_registre est fourni)
            period_start: Début de période optionnel (inclus, champ created_at)
            period_end: Fin de période optionnelle (exclue, champ created_at)
            filtre_registre: Filtre du registre à utiliser à la place des e-mails
            limite: Nombre maximal de lignes (toutes si None)

        Returns:
            Liste des lignes formatées, prix en euros (taux et marge de l'organisme de chaque ligne)
        """
        requete = self._requete_registre(user_emails, period_start, period_end, filtre_registre)
        reglages_par_organisme = {}
        items = []
        for ligne in self.registre.lister(requete, limite):
            organisme = ligne.get("organism_id")
            if organisme not in reglages_par_organisme:
                reglages_par_organisme[organisme] = self.reglages.obtenir_effectifs(organisme)
            items.append(self._ligne_vers_item(ligne, reglages_par_organisme[organisme]))
        return items

    def _totaux_et_resume(self, requete: dict) -> dict[str, Any]:
        """
        Totaux de toute la période et résumé par modèle, calculés par MongoDB (rien n'est chargé ligne à ligne).

        Le prix de chaque ligne est calculé dans le pipeline exactement comme `_ligne_vers_item` : montant compté
        selon le statut (`cout_ligne_usd_micros`), converti avec le taux et la marge de l'organisme de la ligne,
        tronqué au micro-euro, puis additionné. Les sommes sont donc identiques à celles du détail complet. Le
        calcul passe en décimal pour rester exact au-delà de la précision d'un nombre à virgule.

        Le résumé est regroupé par modèle ; son type est celui de la ligne la plus récente du modèle (une
        comparaison s'affiche comme du texte).
        """
        cout_compte = {
            "$switch": {
                "branches": [
                    {
                        "case": {"$eq": ["$statut", StatutConsommation.FINALISEE.value]},
                        "then": {"$ifNull": ["$cost_usd_micros", 0]},
                    },
                    {
                        "case": {"$eq": ["$statut", StatutConsommation.RESERVEE.value]},
                        "then": {"$ifNull": ["$reserved_usd_micros", 0]},
                    },
                ],
                "default": 0,
            }
        }

        # Facteur de prix de chaque organisme présent : taux x (10 000 + marge), d'après ses réglages effectifs
        def facteur(reglages: ReglagesEffectifs) -> int:
            return reglages.taux_usd_eur_micros * (POINTS_DE_BASE_PAR_UNITE + reglages.marge_bp)

        organismes = [o for o in self.registre.organismes(requete) if o]
        branches = []
        for organisme in organismes:
            branches.append(
                {
                    "case": {"$eq": ["$organism_id", organisme]},
                    "then": facteur(self.reglages.obtenir_effectifs(organisme)),
                }
            )
        facteur_sans_organisme = facteur(self.reglages.obtenir_effectifs(None))
        facteur_ligne = facteur_sans_organisme
        if branches:
            facteur_ligne = {"$switch": {"branches": branches, "default": facteur_sans_organisme}}

        prix_ligne = {
            "$floor": {
                "$divide": [
                    {"$multiply": [{"$toDecimal": cout_compte}, {"$toDecimal": facteur_ligne}]},
                    {"$toDecimal": MICROS_PAR_UNITE * POINTS_DE_BASE_PAR_UNITE},
                ]
            }
        }

        pipeline = [
            {"$match": requete},
            {"$addFields": {"_prix": prix_ligne}},
            {
                "$facet": {
                    "total": [{"$group": {"_id": None, "prix": {"$sum": "$_prix"}, "requetes": {"$sum": 1}}}],
                    "resume": [
                        {"$sort": {"created_at": -1}},
                        {
                            "$group": {
                                "_id": "$modelused",
                                "type": {"$first": "$type"},
                                "requetes": {"$sum": 1},
                                "tokens_in": {"$sum": {"$ifNull": ["$tokens_in", 0]}},
                                "tokens_out": {"$sum": {"$ifNull": ["$tokens_out", 0]}},
                                "prix": {"$sum": "$_prix"},
                            }
                        },
                    ],
                }
            },
        ]
        resultat = self.registre.agreger(pipeline)[0]

        def en_micros(valeur) -> int:
            if isinstance(valeur, Decimal128):
                valeur = valeur.to_decimal()
            return int(Decimal(valeur or 0))

        total = resultat["total"][0] if resultat["total"] else {"prix": 0, "requetes": 0}
        resume = []
        for groupe in resultat["resume"]:
            type_groupe = groupe.get("type")
            tokens_in = groupe["tokens_in"]
            tokens_out = groupe["tokens_out"]
            resume.append(
                {
                    "name": groupe["_id"] if groupe["_id"] is not None else "unknown",
                    "type": "text" if type_groupe in (None, TypeConsommation.COMPARISON.value) else type_groupe,
                    "requestCount": groupe["requetes"],
                    "tokensIn": tokens_in,
                    "tokensOut": tokens_out,
                    "totalTokens": tokens_in + tokens_out,
                    "cost": en_micros(groupe["prix"]) / MICROS_PAR_UNITE,
                }
            )
        resume.sort(key=lambda modele: modele["cost"], reverse=True)
        return {
            "total_cost": round(en_micros(total["prix"]) / MICROS_PAR_UNITE, 4),
            "total_requests": total["requetes"],
            "resume_par_modele": resume,
        }

    def _filtre_hierarchie(
        self,
        current_user_email: str,
        current_user_roles: list[str],
        current_user_organism_id: str | None,
    ) -> dict:
        """Périmètre du registre visible selon le rôle. Tout cas sans périmètre défini ne renvoie rien."""
        if "SuperAdmin" in current_user_roles:
            return {}
        if "Admin" in current_user_roles:
            if current_user_organism_id:
                return {"organism_id": str(current_user_organism_id)}
            return FILTRE_AUCUNE_LIGNE
        if "Formateur" in current_user_roles:
            return {"user_email": {"$in": self._perimetre_formateur(current_user_email)["emails"]}}
        return {"user_email": current_user_email}

    def _obtenir_description_niveau_acces(self, roles: list[str]) -> str:
        """Renvoie une description lisible du niveau d'accès."""
        if "SuperAdmin" in roles:
            return "all_users"
        elif "Admin" in roles:
            return "organization"
        elif "Formateur" in roles:
            return "group"
        return "personal"

    def obtenir_options_hierarchie(self, current_user_email: str, current_user_roles: list[str], current_user_organism_id: str | None = None):
        """
        Récupère les options de hiérarchie disponibles pour que l'utilisateur courant filtre les données de consommation.

        Renvoie des options différentes selon le rôle :
        - SuperAdmin : tous les organismes, tous les groupes, tous les utilisateurs
        - Admin : son organisme, les groupes de l'organisme, les utilisateurs de l'organisme
        - Formateur : son groupe, les utilisateurs du groupe
        - Formé : lui-même uniquement
        """
        options = {
            "level": self._obtenir_description_niveau_acces(current_user_roles),
            "available_filters": []
        }

        if "SuperAdmin" in current_user_roles:
            # Récupère tous les organismes
            orgs = list(self.db["organismes_db"].find({}, {"_id": 1, "nom": 1}))
            orgs_list = []
            for org in orgs:
                orgs_list.append({
                    "id": str(org["_id"]),
                    "type": "organization",
                    "name": org.get("nom", "Unknown")
                })
            options["available_filters"].extend(orgs_list)

            # Récupère tous les groupes
            groups = list(self.db["group_db"].find({}, {"_id": 1, "name": 1, "organism_id": 1}))
            groups_list = []
            for group in groups:
                groups_list.append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("name", "Unknown"),
                    "organism_id": str(group.get("organism_id", ""))
                })
            options["available_filters"].extend(groups_list)

            # Récupère tous les utilisateurs avec les infos d'organisme
            users = list(self.db.users_db.find({}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))

            # Construit une table user_id -> groupes d'appartenance
            user_id_to_groups = {}
            all_groups = list(self.db.group_db.find({}, {"_id": 1, "membres": 1}))
            for group in all_groups:
                member_ids = group.get("membres", [])
                for member_id in member_ids:
                    if member_id not in user_id_to_groups:
                        user_id_to_groups[member_id] = []
                    user_id_to_groups[member_id].append(str(group["_id"]))

            users_list = []
            for user in users:
                users_list.append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": user_id_to_groups.get(str(user.get("_id")), [])
                })
            options["available_filters"].extend(users_list)

        elif "Admin" in current_user_roles and current_user_organism_id:
            # Récupère son organisme
            try:
                org_id = ObjectId(current_user_organism_id)
            except (ValueError, InvalidId):
                org_id = current_user_organism_id

            org = self.db["organismes_db"].find_one({"_id": org_id})
            if org:
                options["available_filters"].append({
                    "id": str(org["_id"]),
                    "type": "organization",
                    "name": org.get("nom", "Unknown")
                })

            # Récupère tous les groupes de son organisme
            groups = list(self.db["group_db"].find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "name": 1}))
            groups_list = []
            for group in groups:
                groups_list.append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("name", "Unknown")
                })
            options["available_filters"].extend(groups_list)

            # Récupère tous les utilisateurs de son organisme
            users = list(self.db["users_db"].find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))

            # Construit une table user_id -> groupes d'appartenance (dans cet organisme uniquement)
            user_id_to_groups = {}
            org_groups = list(self.db.group_db.find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "membres": 1}))
            for group in org_groups:
                member_ids = group.get("membres", [])
                for member_id in member_ids:
                    if member_id not in user_id_to_groups:
                        user_id_to_groups[member_id] = []
                    user_id_to_groups[member_id].append(str(group["_id"]))

            users_list = []
            for user in users:
                users_list.append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": user_id_to_groups.get(str(user.get("_id")), [])
                })
            options["available_filters"].extend(users_list)

        elif "Formateur" in current_user_roles:
            perimetre = self._perimetre_formateur(current_user_email)
            # Ses groupes
            for group in perimetre["groupes"]:
                options["available_filters"].append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("name", "Unknown")
                })

            # Lui-même et les utilisateurs de ses groupes
            users_data = list(self.db["users_db"].find({"email": {"$in": perimetre["emails"]}}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))
            users_list = []
            for user in users_data:
                users_list.append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": perimetre["groupes_par_email"].get(user["email"], [])
                })
            options["available_filters"].extend(users_list)
        else:
            # Formé : ne montre que lui-même
            user = self.db["users_db"].find_one({"email": current_user_email}, {"_id": 1, "email": 1, "roles": 1})
            if user:
                options["available_filters"].append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", [])
                })

        return options

    def obtenir_usage_par_filtre(
        self,
        current_user_email: str,
        current_user_roles: list[str],
        current_user_organism_id: str | None = None,
        filter_type: str | None = None,
        filter_id: str | None = None,
        mois: str | None = None
    ):
        """
        Récupère les données de consommation filtrées par entité précise (organisme, groupe ou utilisateur).

        Vérifie que l'utilisateur courant a la permission d'accéder au filtre demandé.
        """
        target_emails = []
        filtre_registre = None  # None : le périmètre est la liste d'e-mails
        display_level = filter_type or self._obtenir_description_niveau_acces(current_user_roles)

        # Si aucun filtre n'est précisé, utilise la hiérarchie par défaut
        if not filter_type or not filter_id:
            filtre_registre = self._filtre_hierarchie(
                current_user_email, current_user_roles, current_user_organism_id
            )
            display_level = self._obtenir_description_niveau_acces(current_user_roles)
        else:
            # Traite le filtre précis selon son type
            if filter_type == "organization":
                # Seuls SuperAdmin et Admin peuvent consulter les données d'un organisme
                if "SuperAdmin" in current_user_roles or "Admin" in current_user_roles and str(current_user_organism_id) == str(filter_id):
                    filtre_registre = {"organism_id": str(filter_id)}
                display_level = "organization"

            elif filter_type == "group":
                # SuperAdmin, Admin (si le groupe est dans son organisme), et Formateur (si le groupe est le sien)
                if "SuperAdmin" in current_user_roles:
                    target_emails = self._obtenir_utilisateurs_par_groupe(filter_id)
                elif "Admin" in current_user_roles and current_user_organism_id:
                    # Vérifie que le groupe est dans l'organisme de l'admin
                    group = self.db["group_db"].find_one({"_id": {"$in": vers_object_ids([str(filter_id)]) + [str(filter_id)]}})
                    if group and str(group.get("organism_id")) == str(current_user_organism_id):
                        target_emails = self._obtenir_utilisateurs_par_groupe(filter_id)
                elif "Formateur" in current_user_roles:
                    perimetre = self._perimetre_formateur(current_user_email)
                    identifiants_groupes = []
                    for groupe in perimetre["groupes"]:
                        identifiants_groupes.append(str(groupe["_id"]))
                    if str(filter_id) in identifiants_groupes:
                        for adresse in self._obtenir_utilisateurs_par_groupe(filter_id):
                            if adresse in perimetre["emails"]:
                                target_emails.append(adresse)
                display_level = "group"

            elif filter_type == "user":
                # SuperAdmin, Admin (si l'utilisateur est dans son organisme), et Formateur (si l'utilisateur est dans son groupe) peuvent consulter un utilisateur précis
                if "SuperAdmin" in current_user_roles:
                    target_emails = [filter_id]
                elif "Admin" in current_user_roles and current_user_organism_id:
                    user = self.db["users_db"].find_one({"email": filter_id})
                    if user and str(user.get("organism_id")) == str(current_user_organism_id):
                        target_emails = [filter_id]
                elif "Formateur" in current_user_roles:
                    # Vérifie que l'utilisateur est dans le périmètre du formateur (lui-même ou un membre de ses groupes)
                    if filter_id in self._perimetre_formateur(current_user_email)["emails"]:
                        target_emails = [filter_id]
                elif filter_id == current_user_email:
                    target_emails = [filter_id]
                display_level = "personal"

        # Totaux et résumé par modèle sur toute la période (MongoDB), détail limité aux lignes les plus récentes
        debut, fin = self._bornes_du_mois(mois)
        requete = self._requete_registre(target_emails, debut, fin, filtre_registre)
        return {
            **self._totaux_et_resume(requete),
            "details": self._obtenir_usage_combine(
                target_emails, debut, fin, filtre_registre=filtre_registre, limite=LIMITE_DETAILS
            ),
            "details_limite": LIMITE_DETAILS,
            "access_level": display_level,
            "filtered_by": {"type": filter_type, "id": filter_id} if filter_type and filter_id else None,
        }
