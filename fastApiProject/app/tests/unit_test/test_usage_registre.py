"""Tests de la page de consommation lue dans le registre : périmètres par rôle, conversion en euros, statuts.

Le registre est alimenté directement ; les réglages (taux, marge) sont remplacés par des valeurs fixes.
"""

import uuid
from datetime import datetime, timezone

import pytest
from app.crud import usage_crud as module_usage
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
    monkeypatch.setattr(usage.reglages, "obtenir_effectifs", lambda organism_id: reglages())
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
            crud.reglages, "obtenir_effectifs", lambda organism_id: reglages(900_000, 2_000)
        )
        semer(mongo_access, 10 * USD)

        usage = crud._totaux_et_resume(crud._requete_registre([f"eleve{DOMAINE}"]))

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
            "obtenir_effectifs",
            lambda organism_id: par_organisme[organism_id],
        )
        semer(mongo_access, 2 * USD, user="a", organism_id=ORG_A)
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        items = crud._obtenir_usage_combine([f"a{DOMAINE}", f"b{DOMAINE}"])

        couts = {item["user_email"]: item["cost"] for item in items}
        assert couts == {f"a{DOMAINE}": 2.0, f"b{DOMAINE}": 3.0}

    def test_comparaison_compte_comme_du_texte(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, type_ligne=TypeConsommation.COMPARISON)

        item = crud._obtenir_usage_combine([f"eleve{DOMAINE}"])[0]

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

        en_cours = crud._obtenir_usage_combine([f"en-cours{DOMAINE}"])[0]
        en_echec = crud._obtenir_usage_combine([f"en-echec{DOMAINE}"])[0]

        assert en_cours["cost"] == 1.0
        assert en_cours["statut"] == "reservee"
        assert en_echec["cost"] == 0.0
        assert en_echec["statut"] == "liberee"

    def test_tokens_et_modele(self, mongo_access, crud):
        semer(mongo_access, modele="mistral-small", tokens_in=120, tokens_out=30)

        item = crud._obtenir_usage_combine([f"eleve{DOMAINE}"])[0]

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

        tout = crud._obtenir_usage_combine([email])
        depuis_mars = crud._obtenir_usage_combine(
            [email], period_start=datetime(2026, 3, 1)
        )
        avant_aout = crud._obtenir_usage_combine([email], period_end=datetime(2026, 8, 1))
        mars = crud._obtenir_usage_combine(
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
            crud._obtenir_usage_combine(
                [f"eleve{DOMAINE}"], datetime(2026, 3, 1), datetime(2026, 4, 1)
            )
            == []
        )

    def test_tri_du_plus_recent_au_plus_ancien(self, mongo_access, crud):
        semer(
            mongo_access, 1 * USD, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)
        )
        semer(
            mongo_access, 2 * USD, created_at=datetime(2026, 6, 1, tzinfo=timezone.utc)
        )

        items = crud._obtenir_usage_combine([f"eleve{DOMAINE}"])

        assert [item["cost"] for item in items] == [2.0, 1.0]


class TestPerimetres:
    def test_liste_d_emails_vide_ne_renvoie_rien(self, mongo_access, crud):
        """Régression : une liste vide devenait un filtre vide et renvoyait toute la consommation."""
        semer(mongo_access, 5 * USD)

        assert crud._obtenir_usage_combine([]) == []

    def test_formateur_sans_groupe_ne_voit_rien(self, mongo_access, crud):
        semer(mongo_access, 5 * USD)

        usage = crud.obtenir_usage_par_filtre(
            f"formateur{DOMAINE}", ["Formateur"], ORG_A
        )

        assert usage["total_requests"] == 0
        assert usage["access_level"] == "group"

    def test_formateur_filtre_organisation_ne_voit_rien(self, mongo_access, crud):
        semer(mongo_access, 5 * USD)

        usage = crud.obtenir_usage_par_filtre(
            f"formateur{DOMAINE}",
            ["Formateur"],
            ORG_A,
            filter_type="organization",
            filter_id=ORG_A,
        )

        assert usage["total_requests"] == 0

    def test_superadmin_voit_tout_le_registre(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a", organism_id=ORG_A)
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        usage = crud.obtenir_usage_par_filtre(f"super{DOMAINE}", ["SuperAdmin"])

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

        usage = crud.obtenir_usage_par_filtre(f"admin{DOMAINE}", ["Admin"], ORG_A)

        emails = {item["user_email"] for item in usage["details"]}
        assert f"ancien-utilisateur-supprime{DOMAINE}" in emails
        assert f"autre{DOMAINE}" not in emails

    def test_admin_sans_organisme_ne_voit_rien(self, mongo_access, crud):
        semer(mongo_access, 1 * USD)

        usage = crud.obtenir_usage_par_filtre(f"admin{DOMAINE}", ["Admin"], None)

        assert usage["total_requests"] == 0

    def test_forme_ne_voit_que_lui(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="moi")
        semer(mongo_access, 2 * USD, user="autre")

        usage = crud.obtenir_usage_par_filtre(f"moi{DOMAINE}", ["Formé"], ORG_A)

        assert [item["user_email"] for item in usage["details"]] == [f"moi{DOMAINE}"]
        assert usage["access_level"] == "personal"

    def test_filtre_organisme_pour_un_admin_de_cet_organisme(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a", organism_id=ORG_A)
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        usage = crud.obtenir_usage_par_filtre(
            f"admin{DOMAINE}",
            ["Admin"],
            ORG_A,
            filter_type="organization",
            filter_id=ORG_A,
        )

        assert [item["user_email"] for item in usage["details"]] == [f"a{DOMAINE}"]

    def test_admin_ne_lit_pas_un_autre_organisme(self, mongo_access, crud):
        semer(mongo_access, 2 * USD, user="b", organism_id=ORG_B)

        usage = crud.obtenir_usage_par_filtre(
            f"admin{DOMAINE}",
            ["Admin"],
            ORG_A,
            filter_type="organization",
            filter_id=ORG_B,
        )

        assert usage["total_requests"] == 0

    def test_filtre_utilisateur_pour_le_superadmin(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a")
        semer(mongo_access, 2 * USD, user="b")

        usage = crud.obtenir_usage_par_filtre(
            f"super{DOMAINE}",
            ["SuperAdmin"],
            None,
            filter_type="user",
            filter_id=f"b{DOMAINE}",
        )

        assert usage["total_cost"] == 2.0
        assert usage["filtered_by"] == {"type": "user", "id": f"b{DOMAINE}"}

    def test_sans_filtre_le_superadmin_voit_tout(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, user="a")

        usage = crud.obtenir_usage_par_filtre(f"super{DOMAINE}", ["SuperAdmin"], None)

        assert usage["access_level"] == "all_users"
        assert usage["total_requests"] >= 1

    def test_filtre_aucune_ligne_n_est_un_filtre_vide(self):
        assert FILTRE_AUCUNE_LIGNE != {}


class TestTotauxCalculesParMongo:
    """Totaux et résumé par modèle calculés par MongoDB : mêmes chiffres que l'addition du détail complet."""

    def test_totaux_et_resume_egaux_a_l_addition_du_detail(self, mongo_access, crud, monkeypatch):
        par_organisme = {ORG_A: reglages(923_457, 1_750), ORG_B: reglages(1_000_000, 0)}
        monkeypatch.setattr(
            crud.reglages, "obtenir_effectifs", lambda organism_id: par_organisme.get(organism_id, reglages())
        )
        lignes = [
            (ORG_A, TypeConsommation.TEXT, StatutConsommation.FINALISEE, StatutCout.FOURNI, 1_234_567, "m1"),
            (ORG_A, TypeConsommation.COMPARISON, StatutConsommation.FINALISEE, StatutCout.FOURNI, 7_777, "m1"),
            (ORG_A, TypeConsommation.IMAGE, StatutConsommation.FINALISEE, StatutCout.MANQUANT, 0, "m2"),
            (ORG_B, TypeConsommation.VIDEO, StatutConsommation.RESERVEE, StatutCout.ESTIME, 2_500_001, "m3"),
            (ORG_B, TypeConsommation.VIDEO, StatutConsommation.LIBEREE, StatutCout.ESTIME, 9_000_000, "m3"),
            (ORG_B, TypeConsommation.TEXT, StatutConsommation.FINALISEE, StatutCout.FOURNI, 333_333, "m1"),
        ]
        debut = datetime(2026, 11, 1, tzinfo=timezone.utc)
        for rang, (organisme, type_ligne, statut, cout_statut, micros, modele) in enumerate(lignes):
            semer(
                mongo_access, micros, user=f"u{rang}", organism_id=organisme, type_ligne=type_ligne,
                statut=statut, cout_statut=cout_statut, modele=modele,
                created_at=debut.replace(minute=rang), tokens_in=10 + rang, tokens_out=rang,
            )
        emails = [f"u{rang}{DOMAINE}" for rang in range(len(lignes))]

        detail = crud._obtenir_usage_combine(emails)
        totaux = crud._totaux_et_resume(crud._requete_registre(emails))

        assert totaux["total_requests"] == len(lignes)
        assert totaux["total_cost"] == round(sum(item["cost"] for item in detail), 4)
        attendu = {}
        for item in detail:
            modele = attendu.setdefault(item["modelused"], {"n": 0, "in": 0, "out": 0, "cout": 0.0})
            modele["n"] += 1
            modele["in"] += item["tokens_in"]
            modele["out"] += item["tokens_out"]
            modele["cout"] += item["cost"]
        obtenu = {m["name"]: m for m in totaux["resume_par_modele"]}
        assert set(obtenu) == set(attendu)
        for nom, valeurs in attendu.items():
            assert obtenu[nom]["requestCount"] == valeurs["n"]
            assert obtenu[nom]["tokensIn"] == valeurs["in"]
            assert obtenu[nom]["tokensOut"] == valeurs["out"]
            assert obtenu[nom]["totalTokens"] == valeurs["in"] + valeurs["out"]
            assert round(obtenu[nom]["cost"], 6) == round(valeurs["cout"], 6)

    def test_resume_trie_par_cout_et_comparaison_affichee_comme_texte(self, mongo_access, crud):
        semer(mongo_access, 1 * USD, modele="petit", type_ligne=TypeConsommation.COMPARISON)
        semer(mongo_access, 5 * USD, modele="gros", type_ligne=TypeConsommation.IMAGE)

        resume = crud._totaux_et_resume(crud._requete_registre([f"eleve{DOMAINE}"]))["resume_par_modele"]

        assert [m["name"] for m in resume] == ["gros", "petit"]
        assert resume[0]["type"] == "image"
        assert resume[1]["type"] == "text"

    def test_detail_limite_aux_lignes_les_plus_recentes(self, mongo_access, crud, monkeypatch):
        monkeypatch.setattr(module_usage, "LIMITE_DETAILS", 3)
        debut = datetime(2026, 11, 1, tzinfo=timezone.utc)
        for rang in range(5):
            semer(mongo_access, 1 * USD, created_at=debut.replace(day=rang + 1))

        usage = crud.obtenir_usage_par_filtre(f"eleve{DOMAINE}", ["Formé"], ORG_A)

        assert usage["total_requests"] == 5
        assert usage["total_cost"] == 5.0
        assert usage["details_limite"] == 3
        jours = [item["created_at"].day for item in usage["details"]]
        assert jours == [5, 4, 3]

    def test_aucune_ligne_donne_des_totaux_nuls(self, mongo_access, crud):
        totaux = crud._totaux_et_resume(crud._requete_registre([]))

        assert totaux == {"total_cost": 0.0, "total_requests": 0, "resume_par_modele": []}
