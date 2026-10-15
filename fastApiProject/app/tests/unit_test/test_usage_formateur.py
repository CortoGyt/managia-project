"""Tests du périmètre de consommation d'un Formateur : lui-même et les membres des groupes dont il fait partie."""

import asyncio
import uuid
from datetime import datetime, timezone

import pytest
from app.crud.usage_crud import UsageCRUD, nom_du_groupe
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.models.reglages_model import ReglagesEffectifs
from bson import ObjectId

USD = 1_000_000
DOMAINE = "@usage-formateur.example"
PREFIXE_GROUPE = "groupe-usage-formateur-"
ORG = ObjectId()
AUTRE_ORG = ObjectId()


def adresse(nom):
    return f"{nom}{DOMAINE}"


@pytest.fixture(autouse=True)
def donnees_propres(mongo_access):
    def nettoyer():
        mongo_access.consommation_collection.delete_many({"user_email": {"$regex": f"{DOMAINE}$"}})
        mongo_access.users_collection.delete_many({"email": {"$regex": f"{DOMAINE}$"}})
        mongo_access.group_collection.delete_many({"name": {"$regex": f"^{PREFIXE_GROUPE}"}})

    nettoyer()
    yield
    nettoyer()


@pytest.fixture
def crud(monkeypatch):
    usage = UsageCRUD()
    monkeypatch.setattr(
        usage.reglages,
        "get_effectifs",
        lambda organism_id: ReglagesEffectifs(
            taux_usd_eur_micros=USD,
            marge_bp=0,
            plafond_organisme_centimes=2_000,
            plafond_utilisateur_centimes=2_000,
        ),
    )
    return usage


def creer_utilisateur(mongo_access, nom, roles, organisme=ORG):
    identifiant = ObjectId()
    document = {"_id": identifiant, "email": adresse(nom), "roles": roles}
    if organisme is not None:
        document["organism_id"] = organisme
    mongo_access.users_collection.insert_one(document)
    return identifiant


def creer_groupe(mongo_access, nom, membres, organisme=ORG):
    identifiant = ObjectId()
    mongo_access.group_collection.insert_one(
        {
            "_id": identifiant,
            "name": f"{PREFIXE_GROUPE}{nom}",
            "organism_id": organisme,
            "membres": [str(membre) for membre in membres],
        }
    )
    return identifiant


def semer(mongo_access, nom, micros_usd=USD):
    maintenant = datetime.now(timezone.utc)
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(
            organism_id=str(ORG),
            user_email=adresse(nom),
            type=TypeConsommation.TEXT,
            modelused="gpt-4o-mini",
            tokens_in=10,
            tokens_out=5,
            statut=StatutConsommation.FINALISEE,
            cout_statut=StatutCout.FOURNI,
            cost_usd_micros=micros_usd,
            request_id=uuid.uuid4().hex,
            created_at=maintenant,
            finalisee_at=maintenant,
        ).model_dump()
    )


def emails_vus(usage):
    resultat = set()
    for item in usage["details"]:
        resultat.add(item["user_email"])
    return resultat


def vue_formateur(crud, nom="formateur"):
    return asyncio.run(crud.get_usage_by_role_hierarchy(adresse(nom), ["Formateur"], str(ORG), None))


@pytest.fixture
def decor(mongo_access):
    """Formateur et deux élèves dans le groupe A, un élève dans le groupe B (autre groupe de l'organisme)."""
    formateur = creer_utilisateur(mongo_access, "formateur", ["Formateur"])
    eleve1 = creer_utilisateur(mongo_access, "eleve1", ["Formé"])
    eleve2 = creer_utilisateur(mongo_access, "eleve2", ["Formé"])
    eleve3 = creer_utilisateur(mongo_access, "eleve3", ["Formé"])
    groupe_a = creer_groupe(mongo_access, "a", [formateur, eleve1, eleve2])
    groupe_b = creer_groupe(mongo_access, "b", [eleve3])
    for nom in ("formateur", "eleve1", "eleve2", "eleve3"):
        semer(mongo_access, nom)
    return {"formateur": formateur, "groupe_a": groupe_a, "groupe_b": groupe_b}


class TestPerimetre:
    def test_voit_lui_meme_et_les_membres_de_son_groupe(self, crud, decor):
        usage = vue_formateur(crud)

        assert emails_vus(usage) == {adresse("formateur"), adresse("eleve1"), adresse("eleve2")}
        assert usage["access_level"] == "group"

    def test_ne_voit_pas_un_groupe_dont_il_n_est_pas_membre(self, crud, decor):
        usage = vue_formateur(crud)

        assert adresse("eleve3") not in emails_vus(usage)

    def test_union_de_plusieurs_groupes(self, mongo_access, crud, decor):
        creer_groupe(mongo_access, "c", [decor["formateur"], mongo_access.users_collection.find_one({"email": adresse("eleve3")})["_id"]])

        usage = vue_formateur(crud)

        assert adresse("eleve3") in emails_vus(usage)

    def test_ecarte_un_admin_membre_du_groupe(self, mongo_access, crud, decor):
        admin = creer_utilisateur(mongo_access, "admin", ["Admin"])
        mongo_access.group_collection.update_one({"_id": decor["groupe_a"]}, {"$push": {"membres": str(admin)}})
        semer(mongo_access, "admin")

        usage = vue_formateur(crud)

        assert adresse("admin") not in emails_vus(usage)

    def test_ecarte_un_membre_d_un_autre_organisme(self, mongo_access, crud, decor):
        etranger = creer_utilisateur(mongo_access, "etranger", ["Formé"], organisme=AUTRE_ORG)
        mongo_access.group_collection.update_one({"_id": decor["groupe_a"]}, {"$push": {"membres": str(etranger)}})
        semer(mongo_access, "etranger")

        usage = vue_formateur(crud)

        assert adresse("etranger") not in emails_vus(usage)

    def test_ignore_un_groupe_d_un_autre_organisme(self, mongo_access, crud, decor):
        creer_groupe(mongo_access, "etranger", [decor["formateur"]], organisme=AUTRE_ORG)

        usage = vue_formateur(crud)

        assert emails_vus(usage) == {adresse("formateur"), adresse("eleve1"), adresse("eleve2")}

    def test_sans_groupe_ne_voit_que_lui(self, mongo_access, crud):
        creer_utilisateur(mongo_access, "seul", ["Formateur"])
        semer(mongo_access, "seul")
        semer(mongo_access, "autre")

        usage = asyncio.run(crud.get_usage_by_role_hierarchy(adresse("seul"), ["Formateur"], str(ORG), None))

        assert emails_vus(usage) == {adresse("seul")}

    def test_sans_organisme_ne_voit_que_lui(self, mongo_access, crud):
        formateur = creer_utilisateur(mongo_access, "sans-org", ["Formateur"], organisme=None)
        eleve = creer_utilisateur(mongo_access, "eleve-sans-org", ["Formé"], organisme=None)
        creer_groupe(mongo_access, "sans-org", [formateur, eleve])
        semer(mongo_access, "sans-org")
        semer(mongo_access, "eleve-sans-org")

        usage = asyncio.run(crud.get_usage_by_role_hierarchy(adresse("sans-org"), ["Formateur"], None, None))

        assert emails_vus(usage) == {adresse("sans-org")}

    def test_compte_inconnu_ne_voit_que_son_adresse(self, mongo_access, crud):
        semer(mongo_access, "eleve1")

        usage = asyncio.run(crud.get_usage_by_role_hierarchy(adresse("fantome"), ["Formateur"], str(ORG), None))

        assert usage["total_requests"] == 0


class TestFiltres:
    def test_filtre_sur_son_groupe(self, crud, decor):
        usage = crud.get_usage_by_filter(
            adresse("formateur"), ["Formateur"], str(ORG), None, filter_type="group", filter_id=str(decor["groupe_a"])
        )

        assert emails_vus(usage) == {adresse("formateur"), adresse("eleve1"), adresse("eleve2")}

    def test_filtre_sur_un_groupe_qui_n_est_pas_le_sien(self, crud, decor):
        usage = crud.get_usage_by_filter(
            adresse("formateur"), ["Formateur"], str(ORG), None, filter_type="group", filter_id=str(decor["groupe_b"])
        )

        assert usage["total_requests"] == 0

    def test_filtre_sur_un_membre_de_son_groupe(self, crud, decor):
        usage = crud.get_usage_by_filter(
            adresse("formateur"), ["Formateur"], str(ORG), None, filter_type="user", filter_id=adresse("eleve1")
        )

        assert emails_vus(usage) == {adresse("eleve1")}

    def test_filtre_sur_un_utilisateur_hors_perimetre(self, crud, decor):
        usage = crud.get_usage_by_filter(
            adresse("formateur"), ["Formateur"], str(ORG), None, filter_type="user", filter_id=adresse("eleve3")
        )

        assert usage["total_requests"] == 0

    def test_filtre_sur_lui_meme(self, crud, decor):
        usage = crud.get_usage_by_filter(
            adresse("formateur"), ["Formateur"], str(ORG), None, filter_type="user", filter_id=adresse("formateur")
        )

        assert emails_vus(usage) == {adresse("formateur")}

    def test_sans_filtre_meme_perimetre_que_la_hierarchie(self, crud, decor):
        usage = crud.get_usage_by_filter(adresse("formateur"), ["Formateur"], str(ORG), None)

        assert emails_vus(usage) == {adresse("formateur"), adresse("eleve1"), adresse("eleve2")}

    def test_filtre_organisme_refuse(self, crud, decor):
        usage = crud.get_usage_by_filter(
            adresse("formateur"), ["Formateur"], str(ORG), None, filter_type="organization", filter_id=str(ORG)
        )

        assert usage["total_requests"] == 0


class TestOptions:
    def test_groupes_et_utilisateurs_de_son_perimetre(self, crud, decor):
        options = crud.get_hierarchy_options(adresse("formateur"), ["Formateur"], str(ORG), None)

        groupes = {}
        utilisateurs = {}
        for filtre in options["available_filters"]:
            if filtre["type"] == "group":
                groupes[filtre["id"]] = filtre["name"]
            else:
                utilisateurs[filtre["id"]] = filtre
        assert options["level"] == "group"
        assert groupes == {str(decor["groupe_a"]): f"{PREFIXE_GROUPE}a"}
        assert set(utilisateurs.keys()) == {adresse("formateur"), adresse("eleve1"), adresse("eleve2")}
        assert utilisateurs[adresse("eleve1")]["group_ids"] == [str(decor["groupe_a"])]


class TestOutils:
    def test_les_membres_d_un_groupe_se_trouvent_par_son_objectid(self, crud, decor):
        emails = crud._get_users_by_group(str(decor["groupe_a"]))

        assert sorted(emails) == sorted([adresse("formateur"), adresse("eleve1"), adresse("eleve2")])

    def test_nom_du_groupe(self):
        assert nom_du_groupe({"name": "Promo 1"}) == "Promo 1"
        assert nom_du_groupe({"nom_identifiant": "Ancien nom"}) == "Ancien nom"
        assert nom_du_groupe({}) == "Unknown"
