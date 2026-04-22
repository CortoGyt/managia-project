import pytest

@pytest.mark.comments
class TestCommentCreation:
    """Tests for comment creation endpoint using Form data."""

    def test_create_comment_success(self, client, login_tokens, sample_comment_data, doc_tracker):
        """Test successful comment creation as a Formateur."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.post(
            "/commentaire/comments/create_comments",
            data={
                "titre": sample_comment_data["titre"],
                "rating": sample_comment_data["rating"],
                "contenu": sample_comment_data["contenu"]
            },
            headers=headers
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        # Consistent tracking for MongoDB cleanup
        if "_id" in data:
            doc_tracker.track("commentaire", data["_id"])
        elif "id" in data:
            doc_tracker.track("commentaire", data["id"])

    def test_create_comment_invalid_rating_boundaries(self, client, login_tokens):
        """Test that ratings outside 1-5 are rejected (expecting 422 Unprocessable Entity)."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}
        
        for invalid_rating in [0, 6]:
            response = client.post(
                "/commentaire/comments/create_comments",
                data={
                    "titre": "Invalid Rating",
                    "rating": invalid_rating,
                    "contenu": "This should fail"
                },
                headers=headers
            )
            # A robust API should return 422 for validation errors
            assert response.status_code == 422, f"Rating {invalid_rating} should have been rejected"

    def test_create_comment_without_authentication(self, client):
        """Verify 401 when no token is provided."""
        response = client.post("/commentaire/comments/create_comments", data={"titre": "test", "rating": 5, "contenu": "test"})
        assert response.status_code == 401


@pytest.mark.comments
class TestCommentRetrieval:
    """Tests for comment retrieval logic."""

    def test_get_all_comments_as_superadmin(self, client, login_tokens):
        """Test retrieving all comments requires SuperAdmin privileges."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/commentaire/comments/read_all", headers=headers)
        
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_all_comments_forbidden_for_student(self, client, login_tokens):
        """Verify that a student cannot read all comments."""
        token = login_tokens["student"]
        headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get("/commentaire/comments/read_all", headers=headers)
        # Depending on your RBAC, this should be 403 (Forbidden)
        assert response.status_code == 403


@pytest.mark.comments
class TestCommentDeletion:
    """Tests for comment deletion and cleanup."""

    def test_delete_comment_flow(self, client, login_tokens, doc_tracker):
        """Create a comment then delete it."""
        auth = {"Authorization": f"Bearer {login_tokens['superadmin']}"}
        
        # 1. Create
        create_res = client.post(
            "/commentaire/comments/create_comments",
            data={"titre": "Delete Me", "rating": 1, "contenu": "Bye bye"},
            headers={"Authorization": f"Bearer {login_tokens['formateur']}"}
        )
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        
        # 2. Delete
        del_res = client.delete(f"/commentaire/comments/{comment_id}", headers=auth)
        
        # Accept 200 or 204 (No Content)
        assert del_res.status_code in [200, 204]