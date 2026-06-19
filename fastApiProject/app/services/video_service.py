import tiktoken
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from bson import ObjectId
from fastApiProject.app.connector.eden_client import EdenAIClient
from fastApiProject.app.crud.video_crud import VideoCRUD
from fastApiProject.app.core.logger import get_logger

logger = get_logger(__name__)

class VideoService:
	def __init__(self, edenai_client: EdenAIClient):
		self.crud = VideoCRUD()
		self.edenai_client = edenai_client

	def _count_tokens(self, text: str) -> int:
		try:
			encoding = tiktoken.get_encoding("cl100k_base")
			return len(encoding.encode(text))
		except Exception as e:
			logger.warning(f"tiktoken failed, falling back to word count: {e}")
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
			target_id = ObjectId(db_id) if isinstance(db_id, str) else db_id
			final_url, final_cost = await self.edenai_client.wait_for_video(public_id, provider)
			if final_url:
				self.crud.update_video_status(target_id, final_url, final_cost, "COMPLETED")
				logger.info(f"DB updated: video ready for {public_id}")
			else:
				self.crud.update_video_status(target_id, "FAILED", final_cost, "FAILED")
				logger.warning(f"DB updated: video failed for {public_id}")
		except Exception as e:
			logger.error(f"Critical background task error: {e}")
			try:
				target_id = ObjectId(db_id) if isinstance(db_id, str) else db_id
				self.crud.update_video_error(target_id, str(e))
			except Exception as inner_e:
				logger.error(f"Could not update error status in DB: {inner_e}")

	async def get_videos_by_user(self, user_email: str) -> List[Dict[str, Any]]:
		return await self.crud.get_videos_by_user(user_email)

	async def get_all_videos(self, user_email: str = None, sort_by: str = "created_at", sort_direction: str = "desc") -> List[Dict[str, Any]]:
		return await self.crud.get_all_videos(user_email, sort_by, sort_direction)

	async def delete_video_by_id(self, video_id: str) -> Dict[str, str]:
		return await self.crud.delete_video_by_id(video_id)
