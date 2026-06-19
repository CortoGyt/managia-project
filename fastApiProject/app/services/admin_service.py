"""
Admin service layer for system configuration operations.

Coordinates:
- Model configuration management
- Validation logic
- Error handling and logging
"""

from typing import List, Dict, Any
from fastApiProject.app.services.models_config_service import ModelsConfigService
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.services.base import ServiceBase
from fastApiProject.app.core.exceptions import ValidationException

logger = get_logger(__name__)


class AdminService(ServiceBase):
    """Service for admin operations with validation and coordination."""

    def __init__(self):
        super().__init__()
        """Initialize with models config service dependency."""
        self.models_config_service = ModelsConfigService()

    def get_models_config(self) -> List[Dict[str, Any]]:
        """
        Fetch all models configuration.

        Returns:
            List[Dict]: List of all models (active and inactive)

        Raises:
            AppException: If service operation fails
        """
        logger.info("Fetching all models configuration")
        models = self.models_config_service.get_all_models()
        logger.debug(f"Retrieved {len(models)} models from config")
        return models

    def toggle_model(
        self,
        model_id: str,
        is_active: bool,
        user_email: str = None
    ) -> Dict[str, Any]:
        """
        Toggle model active/inactive state.

        Validates input, calls service, logs action.

        Args:
            model_id: Model identifier
            is_active: Desired active state
            user_email: Email of user performing action (for audit)

        Returns:
            Dict: Updated model configuration

        Raises:
            ValidationException: If model_id or is_active is invalid
            AppException: If toggle operation fails
        """
        # Validate inputs
        if not model_id:
            raise ValidationException(
                message="Model ID is required",
                log_details=f"Empty model_id provided by {user_email}"
            )

        if is_active is None:
            raise ValidationException(
                message="Active state (is_active) is required",
                log_details=f"Missing is_active for model {model_id} by {user_email}"
            )

        # Audit log
        logger.info(
            f"User {user_email} toggling model {model_id} to active={is_active}"
        )

        # Perform toggle through service
        result = self.models_config_service.toggle_model(model_id, is_active)

        logger.info(f"Model toggled successfully: {model_id} -> {is_active}")
        return result
