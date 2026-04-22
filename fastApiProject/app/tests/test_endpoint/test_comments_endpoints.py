import pytest

@pytest.mark.comments
class TestCommentCreation:
    """Tests for comment creation endpoint using Form data."""

    def test_create_comment_success(self, client, login_tokens, exemple_commentaire_test, doc_tracker):
        """Test successful comment creation as a Formateur using French keys."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # We pass exemple_commentaire_test directly as it now contains 
        # 'titre', 'rating', and 'contenu' keys
        response = client.post(
            "/commentaire/comments/create_comments",
            data=exemple_commentaire_test,
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        # Use the updated 'suivre' method from SuiviDocuments
        comment_id = data.get("_id") or data.get("id")
        doc_tracker.suivre("commentaires", comment_id)

    def test_create_comment_invalid_rating_boundaries(self, client, login_tokens):
        """Verify that ratings outside 1-5 are rejected with 422."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        for invalid_rating in [0, 6]:
            payload = {
                "titre": "Invalid Rating",
                "rating": invalid_rating,
                "contenu": "This should fail validation"
            }
            response = client.post(
                "/commentaire/comments/create_comments",
                data=payload,
                headers=headers
            )
            assert response.status_code == 422, f"Rating {invalid_rating} should have triggered 422"

    def test_create_comment_unauthorized(self, client):
        """Verify that guests (no token) receive a 401."""
        response = client.post(
            "/commentaire/comments/create_comments", 
            data={"titre": "test", "rating": 5, "contenu": "test"}
        )
        assert response.status_code == 401


@pytest.mark.comments
class TestCommentRetrieval:
    """Tests for reading comments with Role-Based Access Control."""

    def test_get_all_comments_as_superadmin(self, client, login_tokens):
        """Verify SuperAdmin can retrieve the full list of comments."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/commentaire/comments/read_all", headers=headers)
        
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_all_comments_forbidden_for_student(self, client, login_tokens):
        """Verify that a student (Formé) is blocked from reading all comments."""
        token = login_tokens["student"] # 'student' is mapped from 'formé' in conftest
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/commentaire/comments/read_all", headers=headers)
        # Expected 403 Forbidden for insufficient role
        assert response.status_code == 403


@pytest.mark.comments
class TestCommentDeletion:
    """Tests for the deletion lifecycle and cleanup."""

    def test_delete_comment_lifecycle(self, client, login_tokens, doc_tracker):
        """Ensure a Formateur can create and a SuperAdmin can delete a comment."""
        admin_token = login_tokens["superadmin"]
        trainer_token = login_tokens["formateur"]
        
        # 1. Create a comment
        create_res = client.post(
            "/commentaire/comments/create_comments",
            data={"titre": "Temporary", "rating": 1, "contenu": "To be deleted"},
            headers={"Authorization": f"Bearer {trainer_token}"}
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        
        # 2. Delete the comment
        del_res = client.delete(
            f"/commentaire/comments/{comment_id}", 
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert del_res.status_code in [200, 204]