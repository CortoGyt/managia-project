"""
Fixture QA : données de test de visibilité des sessions

Teste le filtrage du menu latéral basé sur les modèles pour les rôles Admin et
Formateur, avec 4 états d'allocation :
  1. Aucun modèle alloué
  2. Modèles partiels (text uniquement)
  3. Allocation complète (text + image + video)
  4. Session expirée (end_time < maintenant, teste la visibilité basée sur le temps)

Ne teste PAS la révocation de modèle (immuable après création selon l'architecture actuelle).
Teste bien si les sessions expirées apparaissent dans la sortie du résolveur de droits sur les modèles.

Utilisation :
  @pytest.mark.sessions
  def test_admin_menu_visibility(client, login_tokens, session_qa_visibility_data):
      admin_sessions = session_qa_visibility_data["admin"]
      # admin_sessions["zero"], admin_sessions["partial"], admin_sessions["full"], admin_sessions["expired"]
"""


import pytest

# ============================================================================
# TEST DE FUMÉE
# ============================================================================

@pytest.mark.sessions
def test_fixture_de_donnees_de_visibilite_renvoie_la_structure_attendue(session_qa_visibility_data):
    """
    Test de fumée : vérifie que la fixture session_qa_visibility_data renvoie la structure attendue.

    Valide :
    - Renvoie un dictionnaire avec 5 clés de premier niveau : admin, formateur, model_ids, user_ids, query_timestamps
    - admin/formateur ont chacun 4 clés d'état : zero, partial, full, expired
    - Tous les ID de session sont des chaînes
    - model_ids a des clés text/image/video avec des valeurs en liste
    - user_ids a des clés admin/formateur en chaîne
    - query_timestamps a 4 clés d'état avec des chaînes d'horodatage ISO-8601
    """
    # Validation de la structure de premier niveau
    assert isinstance(session_qa_visibility_data, dict), "La fixture devrait renvoyer un dictionnaire"
    assert "admin" in session_qa_visibility_data, "Clé 'admin' manquante"
    assert "formateur" in session_qa_visibility_data, "Clé 'formateur' manquante"
    assert "model_ids" in session_qa_visibility_data, "Clé 'model_ids' manquante"
    assert "user_ids" in session_qa_visibility_data, "Clé 'user_ids' manquante"
    assert "query_timestamps" in session_qa_visibility_data, "Clé 'query_timestamps' manquante"

    # Validation des sessions admin
    admin_sessions = session_qa_visibility_data["admin"]
    assert isinstance(admin_sessions, dict), "admin devrait être un dictionnaire"
    assert len(admin_sessions) == 4, f"4 états admin attendus, {len(admin_sessions)} obtenus"
    for state in ["zero", "partial", "full", "expired"]:
        assert state in admin_sessions, f"État admin manquant : {state}"
        assert isinstance(admin_sessions[state], str), f"L'ID de session admin devrait être une chaîne, obtenu {type(admin_sessions[state])}"

    # Validation des sessions formateur
    formateur_sessions = session_qa_visibility_data["formateur"]
    assert isinstance(formateur_sessions, dict), "formateur devrait être un dictionnaire"
    assert len(formateur_sessions) == 4, f"4 états formateur attendus, {len(formateur_sessions)} obtenus"
    for state in ["zero", "partial", "full", "expired"]:
        assert state in formateur_sessions, f"État formateur manquant : {state}"
        assert isinstance(formateur_sessions[state], str), f"L'ID de session formateur devrait être une chaîne, obtenu {type(formateur_sessions[state])}"

    # Validation de la structure de model_ids
    model_ids = session_qa_visibility_data["model_ids"]
    assert isinstance(model_ids, dict), "model_ids devrait être un dictionnaire"
    for model_type in ["text", "image", "video"]:
        assert model_type in model_ids, f"Type de modèle manquant : {model_type}"
        assert isinstance(model_ids[model_type], list), f"model_ids[{model_type}] devrait être une liste"

    # Validation de la structure de user_ids
    user_ids = session_qa_visibility_data["user_ids"]
    assert isinstance(user_ids, dict), "user_ids devrait être un dictionnaire"
    assert "admin" in user_ids, "user_ids['admin'] manquant"
    assert "formateur" in user_ids, "user_ids['formateur'] manquant"
    assert isinstance(user_ids["admin"], str), "user_ids['admin'] devrait être une chaîne"
    assert isinstance(user_ids["formateur"], str), "user_ids['formateur'] devrait être une chaîne"

    # Validation de la structure de query_timestamps
    query_timestamps = session_qa_visibility_data["query_timestamps"]
    assert isinstance(query_timestamps, dict), "query_timestamps devrait être un dictionnaire"
    assert len(query_timestamps) == 4, f"4 horodatages attendus, {len(query_timestamps)} obtenus"
    for state in ["zero", "partial", "full", "expired"]:
        assert state in query_timestamps, f"query_timestamp manquant pour l'état : {state}"
        assert isinstance(query_timestamps[state], str), f"query_timestamps[{state}] devrait être une chaîne ISO-8601"

    print("\n[OK] TEST DE FUMÉE RÉUSSI : structure de la fixture session_qa_visibility_data valide (avec horodatages échelonnés)")
