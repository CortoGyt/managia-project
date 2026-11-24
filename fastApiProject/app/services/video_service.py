import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

import tiktoken
from app.connector.eden_client import EdenAIClient
from app.core.exceptions import ExternalServiceException, ResourceNotFoundException
from app.core.logger import get_logger
from app.crud.users_crud import UserCRUD
from app.crud.video_crud import VideoCRUD
from app.services.base import ServiceBase
from app.services.consommation_service import ConsommationService
from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import PyMongoError

logger = get_logger(__name__)

# La tâche de fond interroge EdenAI pendant 30 minutes au plus : au-delà de 45 minutes, une réservation encore
# ouverte est orpheline (redémarrage du serveur, expiration) et doit être réglée par la tâche de rattrapage.
AGE_MINIMUM_RATTRAPAGE = timedelta(minutes=45)
INTERVALLE_RATTRAPAGE_SECONDES = 900
# Au-delà de cet âge, une vidéo qu'EdenAI dit toujours en cours est signalée en erreur critique.
AGE_ALERTE_RESERVATION = timedelta(hours=6)

class VideoService(ServiceBase):
	"""Video service pour la génération et le suivi des vidéos.

	REFACTORISÉ : étend maintenant ServiceBase pour un accès cohérent à MongoDB.

	Accès CRUD direct :
	- Utilise self.crud.inserer_video(), mettre_a_jour_statut_video(), etc. pour des opérations simples
	- VideoCRUD gère toute la structure/serialization des documents (pas d'accès direct à la base de données)
	"""
	def __init__(self, edenai_client: EdenAIClient):
		super().__init__()
		self.crud = VideoCRUD()
		self.edenai_client = edenai_client
		self.consommation = ConsommationService()

	def _compter_tokens(self, text: str) -> int:
		try:
			encoding = tiktoken.get_encoding("cl100k_base")
			return len(encoding.encode(text))
		except (AttributeError, TypeError, ImportError) as e:
			logger.warning(f"tiktoken échoue: {type(e).__name__} - {e}. Retour au comptage des mots.")
			return len(text.split())

	@staticmethod
	def est_video_valide(created_at: datetime) -> bool:
		now = datetime.now(timezone.utc)
		if isinstance(created_at, str):
			created_at = datetime.fromisoformat(created_at)
		if created_at.tzinfo is None:
			created_at = created_at.replace(tzinfo=timezone.utc)
		return (now - created_at) <= timedelta(hours=1)

	async def creer_video_en_attente(self, model_instance, prompt: str, user_email: str, organism_id: str | None = None) -> dict[str, Any]:
		eden_res = await self.edenai_client.appeler_modele_via_fabrique(model_instance, prompt)
		public_id = eden_res.get("public_id")
		if not public_id:
			raise ExternalServiceException("EdenAI", log_details="aucun public_id reçu à la soumission de la vidéo")
		video_id = ObjectId()
		tokens_in = self._compter_tokens(prompt)

		# La vidéo est soumise : on réserve son coût estimé dans le registre avant toute autre écriture.
		self.consommation.reserver_video(
			organism_id=organism_id,
			user_email=user_email,
			modelused=model_instance.model,
			public_id=public_id,
			cout_annonce_usd=eden_res.get("cost"),
			tokens_in=tokens_in,
			ref_collection="video_db",
			ref_id=str(video_id),
		)

		video_data = {
			"_id": video_id,
			"prompt": prompt,
			"video_url": "PENDING",
			"public_id": public_id,
			"provider": model_instance.provider,
			"user_email": user_email,
			"cost": eden_res.get("cost", 0.0),
			"tokens_in": tokens_in,
			"modelused": model_instance.model,
			"type": "video",
			"created_at": datetime.now(timezone.utc)
		}
		self.crud.inserer_video(video_data)
		return video_data

	async def mettre_a_jour_video_apres_sondage(self, db_id: Any, public_id: str, provider: str, organism_id: str | None = None):
		logger.info(f"!!! tâche en arrière-plan démarrée pour public_id {public_id} !!!")
		try:
			target_id = self._analyser_id(db_id, "db_id") if isinstance(db_id, str) else db_id
			final_url, final_cost = await self.edenai_client.attendre_video(public_id, provider)
			if final_url:
				self.crud.mettre_a_jour_statut_video(target_id, final_url, final_cost, "COMPLETED")
				logger.info(f"Base de données mise à jour : vidéo prête pour {public_id}")
				self._regler_reservation(target_id, public_id, final_cost, succes=True, organism_id=organism_id)
			else:
				self.crud.mettre_a_jour_statut_video(target_id, "FAILED", final_cost, "FAILED")
				logger.warning(f"Base de données mise à jour : échec de la vidéo pour {public_id}")
				self._regler_reservation(target_id, public_id, final_cost, succes=False, organism_id=organism_id)
		except TimeoutError as e:
			# On ne sait pas si la vidéo a échoué : la réservation reste ouverte (elle compte dans les plafonds)
			# et la tâche de rattrapage la réglera avec l'état réel chez EdenAI.
			logger.warning(f"Vidéo {public_id} non terminée dans le délai, réservation laissée ouverte : {e}")
		except PyMongoError as e:
			logger.error(f"Erreur MongoDB dans la tâche en arrière-plan : {type(e).__name__} - {e}")
			try:
				target_id = self._analyser_id(db_id, "db_id") if isinstance(db_id, str) else db_id
				self.crud.mettre_a_jour_erreur_video(target_id, str(e))
			except PyMongoError as inner_e:
				logger.error(f"Impossible de mettre à jour le statut d'erreur dans la base de données : {type(inner_e).__name__} - {inner_e}")
		except (ValueError, RuntimeError, TypeError, KeyError) as e:
			logger.error(f"Erreur critique dans la tâche en arrière-plan : {type(e).__name__} - {e}")

	def _regler_reservation(self, video_id: Any, public_id: str, cout_usd: float, succes: bool, organism_id: str | None = None):
		"""Règle la réservation du registre d'une vidéo : finalisée avec le coût réel, ou libérée en cas d'échec."""
		if not succes:
			self.consommation.liberer_video(public_id=public_id, cout_signale_usd=cout_usd)
			return
		video = self.crud.obtenir_video_par_id(str(video_id)) or {}
		self.consommation.finaliser_video(
			public_id=public_id,
			cout_reel_usd=cout_usd,
			organism_id=organism_id,
			user_email=video.get("user_email"),
			modelused=video.get("modelused"),
			tokens_in=video.get("tokens_in", 0),
			ref_collection="video_db",
			ref_id=str(video_id),
		)

	async def rattraper_reservations(self, age_minimum: timedelta = AGE_MINIMUM_RATTRAPAGE) -> dict[str, int]:
		"""Règle les réservations de vidéos restées ouvertes (tâche de fond perdue au redémarrage, délai dépassé).

		Pour chaque réservation plus ancienne que age_minimum, interroge EdenAI une fois : terminée, la vidéo est
		finalisée avec son coût réel ; en échec, la réservation est libérée ; encore en cours ou état inconnu,
		elle reste ouverte. Sans risque de double règlement : un règlement ne s'applique qu'à une ligne réservée.
		Renvoie le nombre de lignes finalisées, libérées et laissées ouvertes.
		"""
		bilan = {"finalisees": 0, "liberees": 0, "ouvertes": 0}
		maintenant = datetime.now(timezone.utc)
		for ligne in self.consommation.reservations_ouvertes_avant(maintenant - age_minimum):
			public_id = ligne["request_id"].removeprefix("video:")
			video = self.crud.obtenir_video_par_id(ligne["ref_id"]) if ligne.get("ref_id") else None
			provider = (video or {}).get("provider")
			if not provider:
				logger.error(f"[RATTRAPAGE] Vidéo {public_id} : fournisseur inconnu, réservation laissée ouverte")
				bilan["ouvertes"] += 1
				continue

			# obtenir_video_par_id renvoie l'identifiant sous forme de chaîne ; la mise à jour attend un ObjectId
			video_id = ObjectId(video["_id"])
			etat, url, cout = await self.edenai_client.verifier_statut_video(public_id, provider)
			if etat == "termine":
				self.crud.mettre_a_jour_statut_video(video_id, url, cout, "COMPLETED")
				self._regler_reservation(video_id, public_id, cout, succes=True, organism_id=ligne.get("organism_id"))
				bilan["finalisees"] += 1
			elif etat == "echec":
				self.crud.mettre_a_jour_statut_video(video_id, "FAILED", cout, "FAILED")
				self._regler_reservation(video_id, public_id, cout, succes=False)
				bilan["liberees"] += 1
			else:
				created_at = ligne["created_at"]
				if created_at.tzinfo is None:
					created_at = created_at.replace(tzinfo=timezone.utc)
				if maintenant - created_at > AGE_ALERTE_RESERVATION:
					logger.critical(f"[RATTRAPAGE] Vidéo {public_id} réservée depuis plus de 6 h, état « {etat} » : à contrôler")
				bilan["ouvertes"] += 1
		if sum(bilan.values()):
			logger.info(f"[RATTRAPAGE] Bilan des réservations de vidéos : {bilan}")
		return bilan

	async def boucle_rattrapage(self, intervalle_secondes: int = INTERVALLE_RATTRAPAGE_SECONDES, delai_initial_secondes: int = 60):
		"""Lance le rattrapage au démarrage (après un court délai) puis à intervalle régulier, jusqu'à l'arrêt du serveur."""
		await asyncio.sleep(delai_initial_secondes)
		while True:
			try:
				await self.rattraper_reservations()
			except Exception as e:  # noqa: BLE001  # INTENTIONNEL : la boucle ne doit jamais s'arrêter sur une erreur ponctuelle
				logger.error(f"[RATTRAPAGE] Échec d'un passage : {type(e).__name__} - {e}")
			await asyncio.sleep(intervalle_secondes)

	async def obtenir_videos_par_utilisateur(self, user_email: str) -> list[dict[str, Any]]:
		return await self.crud.obtenir_videos_par_utilisateur(user_email)

	async def obtenir_toutes_les_videos(self, user_email: str | None = None, sort_by: str = "created_at", sort_direction: str = "desc", current_user=None) -> list[dict[str, Any]]:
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
			logger.info(f"[obtenir_toutes_les_videos] SuperAdmin {current_user.email} accès, user_email filter: {user_email}")
			return await self.crud.obtenir_toutes_les_videos(user_email, sort_by, sort_direction)

		# ========== ADMIN: Limité à l'organisation ==========
		if "Admin" in roles:
			if user_email:
				# Admin demandant les vidéos d'un utilisateur spécifique : vérifier la même organisation
				try:
					target_user = UserCRUD().obtenir_utilisateur_par_email(user_email)
				except ResourceNotFoundException:
					raise HTTPException(status_code=404, detail="Utilisateur introuvable")

				target_org = target_user.get("organism_id")
				admin_org = current_user.organism_id
				if str(target_org) != str(admin_org):
					logger.warning(f"[obtenir_toutes_les_videos] Admin {current_user.email} (organisme {admin_org}) a tenté d'accéder aux vidéos de l'utilisateur {user_email} (organisme {target_org})")
					raise HTTPException(status_code=403, detail="Non autorisé à voir les vidéos de cet utilisateur")

				logger.info(f"[obtenir_toutes_les_videos] Admin {current_user.email} accède aux vidéos de {user_email} (même organisme)")
				return await self.crud.obtenir_toutes_les_videos(user_email, sort_by, sort_direction)
			else:
				# Admin sans user_email : récupérer toutes les vidéos de sa propre organisation
				logger.info(f"[obtenir_toutes_les_videos] Admin {current_user.email} demande toutes les vidéos de l'organisme, récupération des utilisateurs de l'organisme {current_user.organism_id}")

				users_in_org = UserCRUD().obtenir_utilisateurs_par_organisme(current_user.organism_id)
				user_emails_in_org = []
				for utilisateur in users_in_org:
					if utilisateur.get("email"):
						user_emails_in_org.append(utilisateur.get("email"))

				if not user_emails_in_org:
					logger.debug(f"[obtenir_toutes_les_videos] Admin {current_user.email} : l'organisme {current_user.organism_id} n'a aucun utilisateur")
					return []

				logger.info(f"[obtenir_toutes_les_videos] Admin {current_user.email}: requête des vidéos pour {len(user_emails_in_org)} utilisateurs dans l'organisation")
				return await self.crud.obtenir_toutes_les_videos_pour_emails(user_emails_in_org, sort_by, sort_direction)

		# ========== FORMATEUR / FORMÉ: Propriétaire uniquement ==========
		logger.info(f"[obtenir_toutes_les_videos] Formateur/Formé {current_user.email} accès (ignore user_email={user_email})")
		return await self.crud.obtenir_toutes_les_videos(current_user.email, sort_by, sort_direction)

	async def supprimer_video_par_id(self, video_id: str, current_user) -> dict[str, str]:
		video = self.crud.obtenir_video_par_id(video_id)
		if not video:
			return {"message": "Vidéo introuvable"}
		self.verifier_acces_ressource(video, current_user, "delete")
		return await self.crud.supprimer_video_par_id(video_id)
