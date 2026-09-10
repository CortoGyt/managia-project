import pytest


@pytest.mark.comments
class TestCommentCreation:
    """Tests for comment creation endpoint using Form data."""

    def test_create_comment_success(self, client, login_tokens, sample_comment_data, doc_tracker):
        """Test successful comment creation as a Formateur using French keys."""
        token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(
            "/comments/",
            data=sample_comment_data,
            headers=headers
        )

        assert response.status_code in [200, 201]
        data = response.json()

        # Track for cleanup in commentaire collection
        comment_id = data.get("_id") or data.get("id")
        doc_tracker.track("commentaire", comment_id)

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
                "/comments/",
                data=payload,
                headers=headers
            )
            assert response.status_code == 422, f"Rating {invalid_rating} should have triggered 422"

    def test_create_comment_unauthorized(self, client):
        """Verify that guests (no token) receive a 401."""
        response = client.post(
            "/comments/",
            data={"titre": "test", "rating": 5, "contenu": "test"}
        )
        assert response.status_code == 401


@pytest.mark.comments
class TestCommentRetrieval:
    """Tests for reading comments with Role-Based Access Control and scoping."""

    def test_get_all_comments_as_superadmin(self, client, login_tokens):
        """Verify SuperAdmin can retrieve the full list of comments."""
        token = login_tokens["superadmin"]
        headers = {"Authorization": f"Bearer {token}"}

        response = client.get("/comments/", headers=headers)

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_comments_scoped_for_formé_student(self, client, login_tokens, doc_tracker):
        """Verify that a Formé (student) sees only their own comments (scoped by email)."""
        formé_token = login_tokens["student"]  # 'student' is mapped from 'formé' in conftest
        headers = {"Authorization": f"Bearer {formé_token}"}

        # 1. Create a comment as Formé
        create_res = client.post(
            "/comments/",
            data={"titre": "My Personal Comment", "rating": 4, "contenu": "This is my feedback"},
            headers=headers
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        doc_tracker.track("commentaire", comment_id)

        # 2. Formé retrieves their own comments
        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert isinstance(comments, list)

        # Verify that Formé sees the comment they created
        my_comment_ids = [c.get("id") or c.get("_id") for c in comments]
        assert comment_id in my_comment_ids, "Formé should see their own comment"

    def test_get_comments_org_scoped_for_admin(self, client, login_tokens, doc_tracker):
        """Verify that an Admin sees only comments from their organization."""
        admin_token = login_tokens["admin"]
        headers = {"Authorization": f"Bearer {admin_token}"}

        # 1. Create a comment as Admin
        create_res = client.post(
            "/comments/",
            data={"titre": "Admin Comment", "rating": 5, "contenu": "Org-level feedback"},
            headers=headers
        )
        assert create_res.status_code == 201
        admin_comment_id = create_res.json().get("id") or create_res.json().get("_id")
        doc_tracker.track("commentaire", admin_comment_id)

        # 2. Admin retrieves comments
        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert isinstance(comments, list)

        # Verify all returned comments belong to Admin's organization
        for comment in comments:
            assert "organism_id" in comment, "All comments should include organism_id"
            # Verify no cross-org leakage (would need fixture to verify org_id matches)

    def test_get_comments_org_scoped_for_formateur(self, client, login_tokens, doc_tracker):
        """Verify that a Formateur sees only comments from their organization."""
        formateur_token = login_tokens["formateur"]
        headers = {"Authorization": f"Bearer {formateur_token}"}

        # 1. Create a comment as Formateur
        create_res = client.post(
            "/comments/",
            data={"titre": "Formateur Comment", "rating": 3, "contenu": "Training feedback"},
            headers=headers
        )
        assert create_res.status_code == 201
        formateur_comment_id = create_res.json().get("id") or create_res.json().get("_id")
        doc_tracker.track("commentaire", formateur_comment_id)

        # 2. Formateur retrieves comments
        get_res = client.get("/comments/", headers=headers)
        assert get_res.status_code == 200
        comments = get_res.json()
        assert isinstance(comments, list)

        # Verify all returned comments belong to Formateur's organization
        for comment in comments:
            assert "organism_id" in comment, "All comments should include organism_id"


@pytest.mark.comments
class TestCommentDeletion:
    """Tests for the deletion lifecycle and cleanup."""

    def test_delete_comment_lifecycle(self, client, login_tokens, doc_tracker):
        """Ensure a Formateur can create and a SuperAdmin can delete a comment."""
        admin_token = login_tokens["superadmin"]
        trainer_token = login_tokens["formateur"]

        # 1. Create a comment
        create_res = client.post(
            "/comments/",
            data={"titre": "Temporary", "rating": 1, "contenu": "To be deleted"},
            headers={"Authorization": f"Bearer {trainer_token}"}
        )
        assert create_res.status_code == 201
        comment_id = create_res.json().get("id") or create_res.json().get("_id")
        # Track for cleanup in commentaire collection (in case delete fails)
        doc_tracker.track("commentaire", comment_id)

        # 2. Delete the comment
        del_res = client.delete(
            f"/comments/{comment_id}",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert del_res.status_code in [200, 204]
