import tiktoken
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from fastapi import HTTPException
from app.connector.eden_client import EdenAIClient
from app.crud.video_crud import VideoCRUD
from app.services.base import ServiceBase
from app.core.logger import get_logger
from pymongo.errors import PyMongoError

logger = get_logger(__name__)

class VideoService(ServiceBase):
	"""Video service for video generation and polling.

	REFACTORED: Now extends ServiceBase for consistent MongoDB access.

	Direct CRUD access:
	- Uses self.crud.insert_video(), update_video_status(), etc. for straightforward operations
	- VideoCRUD handles all document structure/serialization (no direct db access)
	"""
	def __init__(self, edenai_client: EdenAIClient):
		super().__init__()
		self.crud = VideoCRUD()
		self.edenai_client = edenai_client

	def _count_tokens(self, text: str) -> int:
		try:
			encoding = tiktoken.get_encoding("cl100k_base")
			return len(encoding.encode(text))
		except (AttributeError, TypeError, ImportError) as e:
			logger.warning(f"tiktoken failed: {type(e).__name__} - {e}. Falling back to word count.")
			return len(text.split())

	@staticmethod
	def is_video_valid(created_at: datetime) -> bool:
		now = datetime.now(timezone.utc)
		if isinstance(created_at, str):
			created_at = datetime.fromisoformat(created_at)
		if created_at.tzinfo is None:
			created_at = created_at.replace(tzinfo=timezone.utc)
		return (now - created_at) <= timedelta(hours=1)

	async def create_pending_video(self, model_instance, prompt: str, user_email: str) -> Dict[str, Any]:
		eden_res = await self.edenai_client.call_factory_model(model_instance, prompt)
		public_id = eden_res.get("public_id")
		if not public_id:
			raise RuntimeError("Erreur EdenAI : Aucun public_id reçu.")
		video_data = {
			"prompt": prompt,
			"video_url": "PENDING",
			"public_id": public_id,
			"user_email": user_email,
			"cost": eden_res.get("cost", 0.0),
			"tokens_in": self._count_tokens(prompt),
			"modelused": model_instance.model,
			"type": "video",
			"created_at": datetime.now(timezone.utc)
		}
		db_result = self.crud.insert_video(video_data)
		video_data["_id"] = db_result.inserted_id
		return video_data

	async def update_video_after_polling(self, db_id: Any, public_id: str, provider: str):
		logger.info(f"!!! Background task started for public_id {public_id} !!!")
		try:
			target_id = self._parse_id(db_id, "db_id") if isinstance(db_id, str) else db_id
			final_url, final_cost = await self.edenai_client.wait_for_video(public_id, provider)
			if final_url:
				self.crud.update_video_status(target_id, final_url, final_cost, "COMPLETED")
				logger.info(f"DB updated: video ready for {public_id}")
			else:
				self.crud.update_video_status(target_id, "FAILED", final_cost, "FAILED")
				logger.warning(f"DB updated: video failed for {public_id}")
		except PyMongoError as e:
			logger.error(f"MongoDB error in background task: {type(e).__name__} - {e}")
			try:
				target_id = self._parse_id(db_id, "db_id") if isinstance(db_id, str) else db_id
				self.crud.update_video_error(target_id, str(e))
			except PyMongoError as inner_e:
				logger.error(f"Could not update error status in DB: {type(inner_e).__name__} - {inner_e}")
		except (TimeoutError, ValueError, RuntimeError, TypeError, KeyError) as e:
			logger.error(f"Critical background task error: {type(e).__name__} - {e}")

	async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
		return await self.crud.get_videos_by_user(user_email)

	async def get_all_videos(self, user_email: str = None, sort_by: str = "created_at", sort_direction: str = "desc") -> List[Dict[str, Any]]:
		return await self.crud.get_all_videos(user_email, sort_by, sort_direction)

	def _check_media_access(self, resource: dict, current_user, action: str = "access") -> None:
		"""
		Raise 403 if current_user cannot perform action on this video.
		SuperAdmin: bypass entirely.
		Admin: allowed only if the resource owner is in the same organization.
		Everyone else: owner only (resource["user_email"] == current_user.email).
		"""
		if not current_user:
			raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

		owner_email = resource.get("user_email")
		if owner_email == current_user.email:
			return

		roles = current_user.roles or []
		if "SuperAdmin" in roles:
			return

		if "Admin" in roles:
			from app.crud.users_crud import UserCRUD
			owner = UserCRUD().get_user_by_email(owner_email)
			owner_org = owner.get("organism_id") if owner else None
			if owner_org and str(owner_org) == str(current_user.organism_id):
				return
			raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

		raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

	async def delete_video_by_id(self, video_id: str, current_user, current_user) -> Dict[str, str]:
		video = self.crud.get_video_by_id(video_id)
		if not video:
			return {"message": "Video not found"}
		self._check_media_access(video, current_user, "delete")
		return await self.crud.delete_video_by_id(video_id)
