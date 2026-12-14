"""Tests de l'endpoint de lecture de la documentation."""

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
    """Tests de la lecture de toute la documentation."""

    def test_lecture_de_toute_la_documentation(self, client, tokens_de_connexion):
        """La liste contient le document de test, avec les champs attendus par le front."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['formateur']}"}

        response = client.get("/documentation/all_docs/", headers=headers)

        assert response.status_code == 200
        docs = response.json()
        assert isinstance(docs, list)

        target_doc = None
        for d in docs:
            if d.get("title") == "Test Doc":
                target_doc = d
                break
        assert target_doc is not None
        assert target_doc["url"] == "https://example.com/testdoc"
        assert target_doc["description"] == "Une entrée de documentation de test."
        assert target_doc["categorie"] == "general"
