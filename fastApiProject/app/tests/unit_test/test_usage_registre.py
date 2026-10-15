"""Tests de la page de consommation lue dans le registre : périmètres par rôle, conversion en euros, statuts.

Le registre est alimenté directement ; les réglages (taux, marge) sont remplacés par des valeurs fixes.
"""

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from app.crud.usage_crud import (
    FILTRE_AUCUNE_LIGNE,
    UsageCRUD,
    cout_ligne_usd_micros,
    detail_ligne,
)
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.models.reglages_model import ReglagesEffectifs
from app.services.stats_service import StatsService

USD = 1_000_000
DOMAINE = "@usage-registre.example"
ORG_A = "usage-org-a"
ORG_B = "usage-org-b"


def reglages(taux=1_000_000, marge_bp=0):
    return ReglagesEffectifs(
        taux_usd_eur_micros=taux,
        marge_bp=marge_bp,
        plafond_organisme_centimes=2_000,
        plafond_utilisateur_centimes=2_000,
    )


@pytest.fixture(autouse=True)
def registre_propre(mongo_access):
    collection = mongo_access.consommation_collection
    collection.delete_many({"user_email": {"$regex": f"{DOMAINE}$"}})
    yield
    collection.delete_many({"user_email": {"$regex": f"{DOMAINE}$"}})


@pytest.fixture
def crud(monkeypatch):
    usage = UsageCRUD()
    monkeypatch.setattr(usage.reglages, "get_effectifs", lambda organism_id: reglages())
    return usage


def semer(
    mongo_access,
    micros_usd=USD,
    user="eleve",
    organism_id=ORG_A,
    type_ligne=TypeConsommation.TEXT,
    statut=StatutConsommation.FINALISEE,
    cout_statut=StatutCout.FOURNI,
    modele="gpt-4o-mini",
    created_at=None,
    tokens_in=10,
    tokens_out=5,
):
    champs = {
        "organism_id": organism_id,
        "user_email": f"{user}{DOMAINE}",
        "type": type_ligne,
        "modelused": modele,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "statut": statut,
        "cout_statut": cout_statut,
        "request_id": uuid.uuid4().hex,
        "created_at": created_at or datetime.now(timezone.utc),
    }
    if statut == StatutConsommation.FINALISEE:
        champs["cost_usd_micros"] = (
            None if cout_statut == StatutCout.MANQUANT else micros_usd
        )
        champs["finalisee_at"] = champs["created_at"]
    elif statut == StatutConsommation.RESERVEE:
        champs["reserved_usd_micros"] = micros_usd
    else:
        champs["liberee_at"] = champs["created_at"]
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(**champs).model_dump()
    )


class TestMontantsEtLibelles:
    def test_ligne_finalisee_compte_son_cout(self):
        assert (
            cout_ligne_usd_micros({"statut": "finalisee", "cost_usd_micros": 300})
            == 300
        )

    def test_ligne_finalisee_au_cout_manquant_compte_zero(self):
        assert (
            cout_ligne_usd_micros({"statut": "finalisee", "cost_usd_micros": None}) == 0
        )

    def test_reservation_ouverte_compte_son_estimation(self):
        assert (
            cout_ligne_usd_micros(
                {"statut": "reservee", "reserved_usd_micros": 1_000_000}
            )
            == 1_000_000
        )

    def test_reservation_liberee_ne_compte_rien(self):
        assert (
            cout_ligne_usd_micros(
                {"statut": "liberee", "reserved_usd_micros": 1_000_000}
            )
            == 0
        )

    def test_libelles(self):
        assert (
            detail_ligne(
                {"type": "text", "statut": "finalisee", "cout_statut": "fourni"}
            )
            == "Texte"
        )
        assert (
            detail_ligne(
                {"type": "comparison", "statut": "finalisee", "cout_statut": "fourni"}
            )
            == "Comparaison"
        )
        assert "en cours" in detail_ligne({"type": "video", "statut": "reservee"})
        assert "non facturée" in detail_ligne({"type": "video", "statut": "liberee"})
        assert "non renvoyé" in detail_ligne(
            {"type": "image", "statut": "finalisee", "cout_statut": "manquant"}
        )


class TestConversionEnEuros:
    def test_taux_et_marge_s_appliquent(self, mongo_access, crud, monkeypatch):
        monkeypatch.setattr(
            crud.reglages, "get_effectifs", lambda organism_id: reglages(900_000, 2_000)
        )
        semer(mongo_access, 10 * USD)

        usage = asyncio.run(crud.get_all_user_usage(f"eleve{DOMAINE}"))

        assert usage["total_cost"] == 10.8  # 10 x 0,90 x 1,20

    def test_chaque_organisme_utilise_ses_propres_reglages(
        self, mongo_access, crud, monkeypatch
    ):
        par_organisme = {
            ORG_A: reglages(1_000_000, 0),
            ORG_B: reglages(1_000_000, 5_000),
        }
        monkeypatch.setattr(
            crud.reglages,
            "get_effectifs",
            lambda organism_id: par_organisme[organism_id],
        )
        semer(mongo_access, 2 * USD, user="a", organism_id=ORG_A)
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        items = crud._get_combined_usage([f"a{DOMAINE}", f"b{DOMAINE}"])

        couts = {item["user_email"]: item["cost"] for item in items}
        assert couts == {f"a{DOMAINE}": 2.0, f"b{DOMAINE}": 3.0}

    def test_comparaison_compte_comme_du_texte(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, type_ligne=TypeConsommation.COMPARISON)

        item = crud.items_utilisateur(f"eleve{DOMAINE}")[0]

        assert item["type"] == "text"
        assert item["source"] == "comparison"
        assert item["cost"] == 1.0

    def test_video_en_cours_est_estimee_puis_liberee_vaut_zero(
        self, mongo_access, crud
    ):
        semer(
            mongo_access,
            1 * USD,
            type_ligne=TypeConsommation.VIDEO,
            statut=StatutConsommation.RESERVEE,
            cout_statut=StatutCout.ESTIME,
            user="en-cours",
        )
        semer(
            mongo_access,
            1 * USD,
            type_ligne=TypeConsommation.VIDEO,
            statut=StatutConsommation.LIBEREE,
            cout_statut=StatutCout.ESTIME,
            user="en-echec",
        )

        en_cours = crud.items_utilisateur(f"en-cours{DOMAINE}")[0]
        en_echec = crud.items_utilisateur(f"en-echec{DOMAINE}")[0]

        assert en_cours["cost"] == 1.0
        assert en_cours["statut"] == "reservee"
        assert en_echec["cost"] == 0.0
        assert en_echec["statut"] == "liberee"

    def test_tokens_et_modele(self, mongo_access, crud):
        semer(mongo_access, modele="mistral-small", tokens_in=120, tokens_out=30)

        item = crud.items_utilisateur(f"eleve{DOMAINE}")[0]

        assert (
            item["modelused"],
            item["tokens_in"],
            item["tokens_out"],
            item["total_tokens"],
        ) == ("mistral-small", 120, 30, 150)


class TestPeriodes:
    def test_filtre_par_date_de_l_appel(self, mongo_access, crud):
        semer(
            mongo_access, 1 * USD, created_at=datetime(2026, 1, 15, tzinfo=timezone.utc)
        )
        semer(
            mongo_access, 2 * USD, created_at=datetime(2026, 3, 10, tzinfo=timezone.utc)
        )
        semer(
            mongo_access, 4 * USD, created_at=datetime(2026, 8, 20, tzinfo=timezone.utc)
        )
        email = f"eleve{DOMAINE}"

        tout = crud._get_combined_usage([email])
        depuis_mars = crud._get_combined_usage(
            [email], period_start=datetime(2026, 3, 1)
        )
        avant_aout = crud._get_combined_usage([email], period_end=datetime(2026, 8, 1))
        mars = crud._get_combined_usage(
            [email], datetime(2026, 3, 1), datetime(2026, 4, 1)
        )

        assert len(tout) == 3
        assert sorted(item["cost"] for item in depuis_mars) == [2.0, 4.0]
        assert sorted(item["cost"] for item in avant_aout) == [1.0, 2.0]
        assert [item["cost"] for item in mars] == [2.0]

    def test_borne_de_fin_exclue(self, mongo_access, crud):
        semer(
            mongo_access, 1 * USD, created_at=datetime(2026, 4, 1, tzinfo=timezone.utc)
        )

        assert (
            crud._get_combined_usage(
                [f"eleve{DOMAINE}"], datetime(2026, 3, 1), datetime(2026, 4, 1)
            )
            == []
        )

    def test_mois_en_cours(self, mongo_access, crud):
        semer(mongo_access, 1 * USD)
        semer(
            mongo_access,
            8 * USD,
            created_at=datetime.now(timezone.utc) - timedelta(days=70),
        )

        usage = asyncio.run(crud.get_current_month_usage(f"eleve{DOMAINE}"))

        assert usage["total_requests"] == 1
        assert usage["total_cost"] == 1.0

    def test_tri_du_plus_recent_au_plus_ancien(self, mongo_access, crud):
        semer(
            mongo_access, 1 * USD, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)
        )
        semer(
            mongo_access, 2 * USD, created_at=datetime(2026, 6, 1, tzinfo=timezone.utc)
        )

        items = crud.items_utilisateur(f"eleve{DOMAINE}")

        assert [item["cost"] for item in items] == [2.0, 1.0]


class TestPerimetres:
    def test_liste_d_emails_vide_ne_renvoie_rien(self, mongo_access, crud):
        """Régression : une liste vide devenait un filtre vide et renvoyait toute la consommation."""
        semer(mongo_access, 5 * USD)

        assert crud._get_combined_usage([]) == []

    def test_formateur_sans_groupe_ne_voit_rien(self, mongo_access, crud):
        semer(mongo_access, 5 * USD)

        usage = asyncio.run(
            crud.get_usage_by_role_hierarchy(
                f"formateur{DOMAINE}", ["Formateur"], ORG_A, None
            )
        )

        assert usage["total_requests"] == 0
        assert usage["access_level"] == "group"

    def test_formateur_filtre_organisation_ne_voit_rien(self, mongo_access, crud):
        semer(mongo_access, 5 * USD)

        usage = crud.get_usage_by_filter(
            f"formateur{DOMAINE}",
            ["Formateur"],
            ORG_A,
            None,
            filter_type="organization",
            filter_id=ORG_A,
        )

        assert usage["total_requests"] == 0

    def test_superadmin_voit_tout_le_registre(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a", organism_id=ORG_A)
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        usage = asyncio.run(
            crud.get_usage_by_role_hierarchy(f"super{DOMAINE}", ["SuperAdmin"])
        )

        emails = {item["user_email"] for item in usage["details"]}
        assert {f"a{DOMAINE}", f"b{DOMAINE}"} <= emails
        assert usage["access_level"] == "all_users"

    def test_admin_voit_son_organisme_y_compris_un_utilisateur_supprime(
        self, mongo_access, crud
    ):
        semer(
            mongo_access, 1 * USD, user="ancien-utilisateur-supprime", organism_id=ORG_A
        )
        semer(mongo_access, 2 * USD, user="autre", organism_id=ORG_B)

        usage = asyncio.run(
            crud.get_usage_by_role_hierarchy(f"admin{DOMAINE}", ["Admin"], ORG_A)
        )

        emails = {item["user_email"] for item in usage["details"]}
        assert f"ancien-utilisateur-supprime{DOMAINE}" in emails
        assert f"autre{DOMAINE}" not in emails

    def test_admin_sans_organisme_ne_voit_rien(self, mongo_access, crud):
        semer(mongo_access, 1 * USD)

        usage = asyncio.run(
            crud.get_usage_by_role_hierarchy(f"admin{DOMAINE}", ["Admin"], None)
        )

        assert usage["total_requests"] == 0

    def test_forme_ne_voit_que_lui(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="moi")
        semer(mongo_access, 2 * USD, user="autre")

        usage = asyncio.run(
            crud.get_usage_by_role_hierarchy(f"moi{DOMAINE}", ["Formé"], ORG_A)
        )

        assert [item["user_email"] for item in usage["details"]] == [f"moi{DOMAINE}"]
        assert usage["access_level"] == "personal"

    def test_filtre_organisme_pour_un_admin_de_cet_organisme(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a", organism_id=ORG_A)
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        usage = crud.get_usage_by_filter(
            f"admin{DOMAINE}",
            ["Admin"],
            ORG_A,
            None,
            filter_type="organization",
            filter_id=ORG_A,
        )

        assert [item["user_email"] for item in usage["details"]] == [f"a{DOMAINE}"]

    def test_admin_ne_lit_pas_un_autre_organisme(self, mongo_access, crud):
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        usage = crud.get_usage_by_filter(
            f"admin{DOMAINE}",
            ["Admin"],
            ORG_A,
            None,
            filter_type="organization",
            filter_id=ORG_B,
        )

        assert usage["total_requests"] == 0

    def test_filtre_utilisateur_pour_le_superadmin(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a")
        semer(mongo_access, 2 * USD, user="b")

        usage = crud.get_usage_by_filter(
            f"super{DOMAINE}",
            ["SuperAdmin"],
            None,
            None,
            filter_type="user",
            filter_id=f"b{DOMAINE}",
        )

        assert usage["total_cost"] == 2.0
        assert usage["filtered_by"] == {"type": "user", "id": f"b{DOMAINE}"}

    def test_sans_filtre_le_superadmin_voit_tout(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a")

        usage = crud.get_usage_by_filter(f"super{DOMAINE}", ["SuperAdmin"], None, None)

        assert usage["access_level"] == "all_users"
        assert usage["total_requests"] >= 1

    def test_filtre_aucune_ligne_n_est_un_filtre_vide(self):
        assert FILTRE_AUCUNE_LIGNE != {}


class TestStatistiques:
    def test_statistiques_par_modele_depuis_le_registre(
        self, mongo_access, monkeypatch
    ):
        service = StatsService()
        monkeypatch.setattr(
            service.usage.reglages, "get_effectifs", lambda organism_id: reglages()
        )
        semer(mongo_access, 1 * USD, modele="gpt-4o-mini", tokens_in=10, tokens_out=5)
        semer(mongo_access, 2 * USD, modele="gpt-4o-mini", tokens_in=20, tokens_out=5)
        semer(
            mongo_access,
            3 * USD,
            modele="dall-e-3",
            type_ligne=TypeConsommation.IMAGE,
            tokens_in=7,
            tokens_out=0,
        )
        semer(
            mongo_access,
            1 * USD,
            modele="gpt-4o-mini",
            type_ligne=TypeConsommation.COMPARISON,
        )

        lignes = asyncio.run(service.get_global_usage(f"eleve{DOMAINE}"))

        par_cle = {(ligne["model"], ligne["type"]): ligne for ligne in lignes}
        assert par_cle[("gpt-4o-mini", "Text")]["total_cost"] == 4.0
        assert par_cle[("gpt-4o-mini", "Text")]["request_count"] == 3
        assert par_cle[("dall-e-3", "Image")]["total_cost"] == 3.0
        assert par_cle[("dall-e-3", "Image")]["total_tokens"] == 7
