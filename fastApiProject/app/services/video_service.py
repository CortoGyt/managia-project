from datetime import datetime, timedelta, timezone
from typing import Any

import tiktoken
from app.connector.eden_client import EdenAIClient
from app.core.exceptions import ResourceNotFoundException
from app.core.logger import get_logger
from app.crud.video_crud import VideoCRUD
from app.services.base import ServiceBase
from fastapi import HTTPException
from pymongo.errors import PyMongoError

logger = get_logger(__name__)

class VideoService(ServiceBase):
	"""Video service pour la génération et le suivi des vidéos.

	REFACTORISÉ : étend maintenant ServiceBase pour un accès cohérent à MongoDB.

	Accès CRUD direct :
	- Utilise self.crud.insert_video(), update_video_status(), etc. pour des opérations simples
	- VideoCRUD gère toute la structure/serialization des documents (pas d'accès direct à la base de données)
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
			logger.warning(f"tiktoken échoue: {type(e).__name__} - {e}. Retour au comptage des mots.")
			return len(text.split())

	@staticmethod
	def is_video_valid(created_at: datetime) -> bool:
		now = datetime.now(timezone.utc)
		if isinstance(created_at, str):
			created_at = datetime.fromisoformat(created_at)
		if created_at.tzinfo is None:
			created_at = created_at.replace(tzinfo=timezone.utc)
		return (now - created_at) <= timedelta(hours=1)

	async def create_pending_video(self, model_instance, prompt: str, user_email: str) -> dict[str, Any]:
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
		logger.info(f"!!! tâche en arrière-plan démarrée pour public_id {public_id} !!!")
		try:
			target_id = self._parse_id(db_id, "db_id") if isinstance(db_id, str) else db_id
			final_url, final_cost = await self.edenai_client.wait_for_video(public_id, provider)
			if final_url:
				self.crud.update_video_status(target_id, final_url, final_cost, "COMPLETED")
				logger.info(f"Base de données mise à jour : vidéo prête pour {public_id}")
			else:
				self.crud.update_video_status(target_id, "FAILED", final_cost, "FAILED")
				logger.warning(f"Base de données mise à jour : échec de la vidéo pour {public_id}")
		except PyMongoError as e:
			logger.error(f"Erreur MongoDB dans la tâche en arrière-plan : {type(e).__name__} - {e}")
			try:
				target_id = self._parse_id(db_id, "db_id") if isinstance(db_id, str) else db_id
				self.crud.update_video_error(target_id, str(e))
			except PyMongoError as inner_e:
				logger.error(f"Impossible de mettre à jour le statut d'erreur dans la base de données : {type(inner_e).__name__} - {inner_e}")
		except (TimeoutError, ValueError, RuntimeError, TypeError, KeyError) as e:
			logger.error(f"Erreur critique dans la tâche en arrière-plan : {type(e).__name__} - {e}")

	async def get_videos_by_user(self, user_email: str) -> list[dict[str, Any]]:
		return await self.crud.get_videos_by_user(user_email)

	async def get_all_videos(self, user_email: str | None = None, sort_by: str = "created_at", sort_direction: str = "desc", current_user=None) -> list[dict[str, Any]]:
		"""
		Récupère les vidéos avec application des droits de propriété et de portée.

		Contrôle d'accès :
		- SuperAdmin : peut demander n'importe quel user_email ou None (récupère toutes les vidéos de tous les utilisateurs)
		- Admin : si user_email fourni, doit appartenir à la même organisation ; si None, récupère toutes les vidéos de sa propre organisation
		- Formateur/Formé : le paramètre user_email est ignoré, forcé à current_user.email

		Arguments :
			user_email : Filtre d'email optionnel
			sort_by : Champ par lequel trier (par défaut : created_at)
			sort_direction : Direction du tri - 'asc' ou 'desc' (par défaut : 'desc')
			current_user : Utilisateur authentifié actuel (requis pour le contrôle d'accès)

		Retourne :
			Liste des documents vidéo

		Exceptions levées :
			HTTPException(403) : Si l'utilisateur n'a pas la permission de voir les vidéos demandées
			HTTPException(404) : Si l'utilisateur demandé est introuvable (cas Admin)
		"""
		if not current_user:
			raise HTTPException(status_code=403, detail="Authentification requise")

		roles = current_user.roles or []

		# ========== SUPERADMIN: Pas de restrictions ==========
		if "SuperAdmin" in roles:
			logger.info(f"[get_all_videos] SuperAdmin {current_user.email} accès, user_email filter: {user_email}")
			return await self.crud.get_all_videos(user_email, sort_by, sort_direction)

		# ========== ADMIN: Limité à l'organisation ==========
		if "Admin" in roles:
			if user_email:
				# Admin demandant les vidéos d'un utilisateur spécifique : vérifier la même organisation
				from app.crud.users_crud import UserCRUD
				try:
					target_user = UserCRUD().get_user_by_email(user_email)
				except ResourceNotFoundException:
					raise HTTPException(status_code=404, detail="Utilisateur introuvable")

				target_org = target_user.get("organism_id")
				admin_org = current_user.organism_id
				if str(target_org) != str(admin_org):
					logger.warning(f"[get_all_videos] Admin {current_user.email} (organisme {admin_org}) a tenté d'accéder aux vidéos de l'utilisateur {user_email} (organisme {target_org})")
					raise HTTPException(status_code=403, detail="Non autorisé à voir les vidéos de cet utilisateur")

				logger.info(f"[get_all_videos] Admin {current_user.email} accède aux vidéos de {user_email} (même organisme)")
				return await self.crud.get_all_videos(user_email, sort_by, sort_direction)
			else:
				# Admin sans user_email : récupérer toutes les vidéos de sa propre organisation
				from app.crud.users_crud import UserCRUD
				logger.info(f"[get_all_videos] Admin {current_user.email} demande toutes les vidéos de l'organisme, récupération des utilisateurs de l'organisme {current_user.organism_id}")

				users_in_org = UserCRUD().get_users_by_organism(current_user.organism_id)
				user_emails_in_org = [u.get("email") for u in users_in_org if u.get("email")]

				if not user_emails_in_org:
					logger.debug(f"[get_all_videos] Admin {current_user.email} : l'organisme {current_user.organism_id} n'a aucun utilisateur")
					return []

				logger.info(f"[get_all_videos] Admin {current_user.email}: requête des vidéos pour {len(user_emails_in_org)} utilisateurs dans l'organisation")
				return await self.crud.get_all_videos_for_emails(user_emails_in_org, sort_by, sort_direction)

		# ========== FORMATEUR / FORMÉ: Propriétaire uniquement ==========
		logger.info(f"[get_all_videos] Formateur/Formé {current_user.email} accès (ignore user_email={user_email})")
		return await self.crud.get_all_videos(current_user.email, sort_by, sort_direction)

	async def delete_video_by_id(self, video_id: str, current_user) -> dict[str, str]:
		video = self.crud.get_video_by_id(video_id)
		if not video:
			return {"message": "Vidéo introuvable"}
		self.check_resource_access(video, current_user, "delete")
		return await self.crud.delete_video_by_id(video_id)
