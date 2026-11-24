"""Tests des endpoints de la documentation : lecture complète ou par catégorie, accès sans jeton,
champs des objets renvoyés."""

import pytest


@pytest.fixture(autouse=True)
def assurer_document_de_test(mongo_access, suivi_documents):
    """Garantit qu'au moins une entrée de documentation existe pour les tests, avec tous les champs requis."""
    doc_data = {
        "titre": "Test Doc",  # champ historique pour la recherche dans les tests
        "title": "Test Doc",  # requis par DocDisplay
        "url": "https://example.com/testdoc",
        "description": "Une entrée de documentation de test.",
        "categorie": "general",
        "contenu": "Lorum Ipsum",
        "is_active": True
    }
    # Utilisation de update_one avec upsert pour éviter les doublons tout en garantissant l'existence
    result = mongo_access.documentation_collection.update_one(
        {"titre": "Test Doc"},
        {"$set": doc_data},
        upsert=True
    )
    # Suivi pour le nettoyage s'il s'agit d'une nouvelle insertion
    if result.upserted_id:
        suivi_documents.suivre_document("documentation", result.upserted_id)

@pytest.mark.documentation
class TestLectureDeLaDocumentation:
    """Tests de récupération de la documentation avec solution de repli pour les bases vides."""

    def test_lecture_de_toute_la_documentation(self, client, tokens_de_connexion):
        """Test de récupération de toute la documentation."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        response = client.get("/documentation/all_docs/", headers=headers)

        assert response.status_code == 200
        docs = response.json()
        assert isinstance(docs, list)
        assert len(docs) >= 1  # Doit contenir au moins notre 'Test Doc'
        found_test_doc = False
        for d in docs:
            if "title" in d and d["title"] == "Test Doc":
                found_test_doc = True
                break
        assert found_test_doc

    def test_lecture_de_la_documentation_par_categorie(self, client, tokens_de_connexion):
        """Test de récupération de la documentation par catégorie."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        # Test d'une catégorie existante
        response = client.get("/documentation/docs/?categorie=general", headers=headers)
        assert response.status_code == 200
        docs = response.json()
        assert isinstance(docs, list)
        for d in docs:
            assert d.get("categorie") == "general"

    def test_categorie_inexistante_renvoie_une_liste_vide(self, client, tokens_de_connexion):
        """Test de récupération de la documentation avec une catégorie inexistante : renvoie une liste vide."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        response = client.get("/documentation/docs/?categorie=void-category", headers=headers)

        assert response.status_code == 200
        assert response.json() == []

    def test_documentation_refusee_sans_jeton(self, client):
        """Vérifie le code 401 Unauthorized pour les invités."""
        response = client.get("/documentation/all_docs/")
        assert response.status_code == 401

@pytest.mark.documentation
class TestChampsDeLaDocumentation:
    """Tests de la structure des métadonnées propres à un document."""

    def test_les_objets_de_documentation_ont_les_champs_obligatoires(self, client, tokens_de_connexion):
        """Vérifie le schéma des objets de documentation renvoyés."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        response = client.get("/documentation/all_docs/", headers=headers)
        docs = response.json()

        # Test de la structure de notre 'Test Doc'
        target_doc = None
        for d in docs:
            if d.get("title") == "Test Doc":
                target_doc = d
                break
        assert target_doc is not None
        assert "categorie" in target_doc
