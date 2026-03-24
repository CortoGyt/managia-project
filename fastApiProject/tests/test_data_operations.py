# INFO : no need for data_cleaning in the app, so no need for tests.

# """
# Data operation and data cleaning endpoint tests.

# Tests cover:
# - Data cleaning operations

# API endpoints:
# - POST /data_operation/data-cleaning - Start a cleaning operation
# - GET /data_operation/data-cleaning/{task_id}/status - Get task status

# NOTE: Many data operations in this file test endpoints that simpaticamente exist in the API.
# Only /data-cleaning and /data-cleaning/{task_id}/status are registered.
# """

# import pytest
# from fastapi.testclient import TestClient
# from io import BytesIO
# from bson import ObjectId

# from main import app

# client = TestClient(app)


# @pytest.mark.data_operations
# class TestDataCleaningOperations:
#     """Tests for data cleaning endpoint."""

#     def test_start_data_cleaning(self, login_tokens, doc_tracker):
#         """Test starting a data cleaning operation."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         # Create a test CSV file
#         file_content = "name,email,age\nJohn,john@test.com,30\nJane,jane@test.com,25"
#         files = {"file": ("test.csv", BytesIO(file_content.encode()), "text/csv")}
        
#         response = client.post(
#             "/data_operation/data-cleaning",
#             files=files,
#             headers=headers
#         )
        
#         # Should return task ID or appropriate error
#         assert response.status_code in [200, 201, 400, 403]
        
#         if response.status_code in [200, 201]:
#             data = response.json()
#             assert "_id" in data or "id" in data
#             task_id = data.get("_id") or data.get("id")
#             doc_tracker.track("data_cleaning_db", ObjectId(task_id) if isinstance(task_id, str) else task_id)

#     def test_get_cleaning_status(self, login_tokens):
#         """Test retrieving data cleaning operation status."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         # Try with a dummy task ID
#         response = client.get(
#             "/data_operation/data-cleaning/dummy-task-id/status",
#             headers=headers
#         )
        
#         # May return 404 or 403 depending on permissions
#         assert response.status_code in [200, 404, 403]

#     def test_data_cleaning_requires_auth(self):
#         """Test data cleaning requires authentication."""
#         file_content = "name,email\nJohn,john@test.com"
#         files = {"file": ("test.csv", BytesIO(file_content.encode()), "text/csv")}
        
#         response = client.post(
#             "/data_operation/data-cleaning",
#             files=files
#         )
        
#         assert response.status_code == 403


# @pytest.mark.data_operations
# @pytest.mark.xfail(reason="Endpoints /data_operation/data_validation/*, /data_operation/data_export/*, /data_operation/data_backup/* are not registered in the API")
# class TestDataValidationUnregisteredEndpoints:
#     """Tests for unregistered data validation endpoints (should fail)."""

#     def test_validate_user_data(self, login_tokens):
#         """Test data validation operation."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_validation/validate",
#             json={"collection": "users"},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]

#     def test_get_validation_results(self, login_tokens):
#         """Test retrieving validation results."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.get(
#             "/data_operation/data_validation/results",
#             headers=headers
#         )
        
#         assert response.status_code == 200

#     def test_fix_invalid_data(self, login_tokens):
#         """Test fixing invalid data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_validation/fix",
#             json={"issue_id": "test-issue"},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]


# @pytest.mark.data_operations
# @pytest.mark.xfail(reason="Endpoint /data_operation/data_export/* not registered in the API")
# class TestDataExport:
#     """Tests for data export operations."""

#     def test_export_collection(self, login_tokens):
#         """Test exporting a collection."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_export/export",
#             json={"collection": "users"},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]

#     def test_export_with_filters(self, login_tokens):
#         """Test exporting with filters."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_export/export",
#             json={
#                 "collection": "users",
#                 "filter": {"is_active": True}
#             },
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]

#     def test_export_requires_admin(self, login_tokens):
#         """Test export requires admin role."""
#         token = login_tokens["formateur"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_export/export",
#             json={"collection": "users"},
#             headers=headers
#         )
        
#         # Should be forbidden for non-admin
#         assert response.status_code == 403


# @pytest.mark.data_operations
# @pytest.mark.xfail(reason="Endpoint /data_operation/data_import/* not registered in the API. Use /data_operation/data-cleaning instead for file uploads.")
# class TestDataImport:
#     """Tests for data import operations."""

#     def test_import_collection_data(self, login_tokens):
#         """Test importing collection data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         import_data = [
#             {"email": "user1@test.com", "name": "User 1"},
#             {"email": "user2@test.com", "name": "User 2"}
#         ]
        
#         response = client.post(
#             "/data_operation/data_import/import",
#             json={"collection": "users", "data": import_data},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]

#     def test_import_requires_admin(self, login_tokens):
#         """Test import requires admin role."""
#         token = login_tokens["formateur"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_import/import",
#             json={"collection": "users", "data": []},
#             headers=headers
#         )
        
#         # Should be forbidden for non-admin
#         assert response.status_code == 403


# @pytest.mark.data_operations
# @pytest.mark.xfail(reason="Endpoint /data_operation/data_backup/* not registered in the API")
# class TestDataBackup:
#     """Tests for data backup operations."""

#     def test_create_backup(self, login_tokens):
#         """Test creating a backup."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_backup/create",
#             json={"name": "backup_test"},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]

#     def test_list_backups(self, login_tokens):
#         """Test listing backups."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.get(
#             "/data_operation/data_backup/list",
#             headers=headers
#         )
        
#         assert response.status_code == 200

#     def test_restore_from_backup(self, login_tokens):
#         """Test restoring from backup."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_backup/restore",
#             json={"backup_id": "test-backup-id"},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201]

#     def test_backup_requires_admin(self, login_tokens):
#         """Test backup operations require admin role."""
#         token = login_tokens["student"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_operation/data_backup/create",
#             json={"name": "test"},
#             headers=headers
#         )
        
#         # Should be forbidden for non-admin
#         assert response.status_code == 403


#     def test_cancel_cleaning_operation(self, login_tokens):
#         """Test canceling a data cleaning operation."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_cleaning/cancel",
#             headers=headers
#         )
        
#         assert response.status_code in [200, 204, 400, 404]

#     def test_get_cleaning_report(self, login_tokens):
#         """Test retrieving data cleaning report."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.get(
#             "/data_cleaning/report",
#             headers=headers
#         )
        
#         assert response.status_code in [200, 404]

#     def test_data_cleaning_requires_admin(self, login_tokens):
#         """Test data cleaning operations require admin role."""
#         token = login_tokens["formateur"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_cleaning/start",
#             json={"target_collection": "users_db"},
#             headers=headers
#         )
        
#         # Should be forbidden
#         assert response.status_code in [403, 401, 400, 404]


# @pytest.mark.data_operations
# class TestDataValidation:
#     """Tests for data validation operations."""

#     def test_validate_user_data(self, login_tokens):
#         """Test validating user data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         validation_params = {
#             "collection": "users_db",
#             "fields": ["email", "password"]
#         }
        
#         response = client.post(
#             "/data_validation/validate",
#             json=validation_params,
#             headers=headers
#         )
        
#         assert response.status_code in [200, 400, 404]

#     def test_get_validation_results(self, login_tokens):
#         """Test retrieving validation results."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.get(
#             "/data_validation/results",
#             headers=headers
#         )
        
#         assert response.status_code in [200, 404]

#     def test_fix_invalid_data(self, login_tokens):
#         """Test fixing invalid data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         fix_params = {
#             "errors": ["test_error"]
#         }
        
#         response = client.post(
#             "/data_validation/fix",
#             json=fix_params,
#             headers=headers
#         )
        
#         assert response.status_code in [200, 400, 404]


# @pytest.mark.data_operations
# class TestDataExport:
#     """Tests for data export operations."""

#     def test_export_collection_data(self, login_tokens):
#         """Test exporting collection data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         export_params = {
#             "collection": "sessions_db",
#             "format": "json"
#         }
        
#         response = client.post(
#             "/data_export/export",
#             json=export_params,
#             headers=headers
#         )
        
#         # Should return file or error
#         assert response.status_code in [200, 400, 404]

#     def test_export_filtered_data(self, login_tokens):
#         """Test exporting filtered collection data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         export_params = {
#             "collection": "sessions_db",
#             "format": "csv",
#             "filter": {"is_active": True}
#         }
        
#         response = client.post(
#             "/data_export/export",
#             json=export_params,
#             headers=headers
#         )
        
#         assert response.status_code in [200, 400, 404]

#     def test_export_requires_admin(self, login_tokens):
#         """Test data export requires admin role."""
#         token = login_tokens["formateur"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_export/export",
#             json={"collection": "sessions_db", "format": "json"},
#             headers=headers
#         )
        
#         # Should be forbidden
#         assert response.status_code in [403, 401, 400, 404]


# @pytest.mark.data_operations
# class TestDataImport:
#     """Tests for data import operations."""

#     @pytest.mark.xfail(reason="Endpoint /data_import/import does not exist in API. Use /data-cleaning instead.")
#     def test_import_collection_data(self, login_tokens):
#         """Test importing collection data."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         import_data = {
#             "collection": "sessions_db",
#             "data": []
#         }
        
#         response = client.post(
#             "/data_import/import",
#             json=import_data,
#             headers=headers
#         )
        
#         # Empty data should be rejected
#         assert response.status_code in [400, 422]

#     def test_import_requires_admin(self, login_tokens):
#         """Test data import requires admin role."""
#         token = login_tokens["formateur"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_import/import",
#             json={"collection": "sessions_db", "data": []},
#             headers=headers
#         )
        
#         # Should be forbidden
#         assert response.status_code in [403, 401, 400, 404]


# @pytest.mark.data_operations
# class TestDataBackup:
#     """Tests for data backup operations."""

#     def test_create_backup(self, login_tokens):
#         """Test creating a data backup."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_backup/create",
#             headers=headers
#         )
        
#         assert response.status_code in [200, 201, 400, 404]

#     def test_list_backups(self, login_tokens):
#         """Test listing available backups."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.get(
#             "/data_backup/list",
#             headers=headers
#         )
        
#         assert response.status_code in [200, 404]

#     def test_restore_backup(self, login_tokens):
#         """Test restoring from backup."""
#         token = login_tokens["superadmin"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_backup/restore",
#             json={"backup_id": "test-backup-id"},
#             headers=headers
#         )
        
#         assert response.status_code in [200, 400, 404]

#     def test_backup_requires_admin(self, login_tokens):
#         """Test backup operations require admin role."""
#         token = login_tokens["formateur"]
#         headers = {"Authorization": f"Bearer {token}"}
        
#         response = client.post(
#             "/data_backup/create",
#             headers=headers
#         )
        
#         # Should be forbidden
#         assert response.status_code in [403, 401, 400, 404]
