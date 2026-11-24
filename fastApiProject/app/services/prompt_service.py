import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

import tiktoken
from app.connector.eden_client import EdenAIClient, lever_erreur_fournisseur
from app.core.constants import MAX_PROMPT_TOKENS
from app.core.logger import get_logger
from app.crud.prompt_crud import PromptCRUD
from app.models.consommation_model import TypeConsommation
from app.services.base import ServiceBase
from app.services.consommation_service import ConsommationService
from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import PyMongoError

logger = get_logger(__name__)

class PromptService(ServiceBase):
    """Prompt service pour les interactions et comparaisons LLM.

    REFACTORISÉ : étend ServiceBase pour un accès cohérent à MongoDB.

    Accès direct à la base de données (creer_prompt, creer_comparaison) :
    - Utilise self.crud.db.insert_one() car PromptCRUD n'a pas de méthodes de création
    - Les insertions simples de documents ne nécessitent pas la surcharge de l'abstraction CRUD
    - Les documents sont construits de manière programmatique, pas à partir de modèles utilisateur
    """
    def __init__(self, eden_client: EdenAIClient):
        super().__init__()
        self.crud = PromptCRUD()
        self.consommation = ConsommationService()
        self.eden_client = eden_client
        self._encoding = tiktoken.get_encoding("cl100k_base")

    def _compter_tokens(self, text: str) -> int:
        """Comptage simple des tokens utilisant tiktoken, retour au comptage des mots en cas d'échec."""
        try:
            return len(self._encoding.encode(text))
        except (AttributeError, TypeError, ImportError) as e:
            logger.warning(f"tiktoken a échoué : {type(e).__name__} - {e}. Retour au comptage des mots.")
            return len(text.split())

    def _verifier_longueur_prompt(self, user_prompt: str) -> int:
        """
        Rejette les prompts dépassant MAX_PROMPT_TOKENS avant tout appel à une API externe.
        Retourne tokens_in pour que les appelants n'aient pas à compter deux fois.
        """
        tokens_in = self._compter_tokens(user_prompt)
        if tokens_in > MAX_PROMPT_TOKENS:
            raise HTTPException(
                status_code=413,
                detail=f"Prompt trop long : {tokens_in} tokens (max {MAX_PROMPT_TOKENS})"
            )
        return tokens_in

    async def creer_prompt(
        self,
        model_instance,
        user_prompt: str,
        user_email: str,
        page: str,
        organism_id: str | None = None
    ) -> dict[str, Any]:
        """Cycle complet : EdenAI -> tokens -> registre de consommation -> MongoDB."""
        tokens_in = self._verifier_longueur_prompt(user_prompt)

        logger.info(f"[PromptService.creer_prompt] Modèle : {model_instance.model}, Page : {page}")
        eden_res = await self.eden_client.appeler_modele_via_fabrique(model_instance, user_prompt)

        generated_response = eden_res.get("generated_response", "")
        tokens_out = self._compter_tokens(generated_response)

        logger.info(f"[OK] [Comptage des tokens] in={tokens_in}, out={tokens_out}, response_len={len(generated_response)}")

        # Le coût est inscrit au registre dès la réponse du fournisseur, avant l'insertion du contenu
        prompt_id = ObjectId()
        self.consommation.enregistrer_appel(
            organism_id=organism_id,
            user_email=user_email,
            type_appel=TypeConsommation.TEXT,
            modelused=model_instance.model,
            resultat_fournisseur=eden_res,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            ref_collection="prompt_db",
            ref_id=str(prompt_id),
        )

        # Erreur du fournisseur : rien n'est enregistré dans l'historique et l'utilisateur reçoit une vraie erreur
        # (le registre a déjà inscrit un éventuel coût facturé)
        if eden_res.get("error"):
            lever_erreur_fournisseur(model_instance.model, eden_res["error"])

        document = {
            "_id": prompt_id,
            "user_email": user_email,
            "user_prompt": user_prompt,
            "generated_response": generated_response,
            "modelused": model_instance.model,
            "page": page,
            "cost": eden_res.get("cost", 0.0),
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "total_tokens": tokens_in + tokens_out,
            "type": "text",
            "created_at": datetime.now(timezone.utc)
        }

        try:
            result = self.crud.db.insert_one(document)
            document["_id"] = str(result.inserted_id)
            return document
        except PyMongoError as e:
            logger.error(f"Erreur MongoDB lors de l'enregistrement du prompt pour {user_email} : {type(e).__name__} - {e}")
            raise

    async def creer_comparaison(
        self,
        model_instance_1,
        model_instance_2,
        user_prompt: str,
        user_email: str,
        page: str,
        organism_id: str | None = None
    ) -> dict[str, Any]:
        """Appel parallèle aux modèles et stockage."""
        tokens_in = self._verifier_longueur_prompt(user_prompt)
        comparison_id = str(uuid.uuid4())

        # return_exceptions : si un des deux appels échoue, l'autre a pourtant été facturé et doit être inscrit
        resultats = await asyncio.gather(
            self.eden_client.appeler_modele_via_fabrique(model_instance_1, user_prompt),
            self.eden_client.appeler_modele_via_fabrique(model_instance_2, user_prompt),
            return_exceptions=True
        )

        comparison_oid = ObjectId()
        instances = [model_instance_1, model_instance_2]
        for position in (0, 1):
            resultat = resultats[position]
            if isinstance(resultat, BaseException):
                continue
            self.consommation.enregistrer_appel(
                organism_id=organism_id,
                user_email=user_email,
                type_appel=TypeConsommation.COMPARISON,
                modelused=instances[position].model,
                resultat_fournisseur=resultat,
                tokens_in=tokens_in,
                tokens_out=self._compter_tokens(resultat.get("generated_response", "")),
                comparison_id=comparison_id,
                request_id=f"{comparison_id}:{position + 1}",
                ref_collection="prompt_db",
                ref_id=str(comparison_oid),
            )

        for resultat in resultats:
            if isinstance(resultat, BaseException):
                raise resultat
        # Un modèle en erreur fait échouer toute la comparaison (le registre a déjà inscrit les coûts facturés)
        for instance, resultat in zip(instances, resultats):
            if resultat.get("error"):
                lever_erreur_fournisseur(instance.model, resultat["error"])
        eden_res_1, eden_res_2 = resultats

        responses = [
            {
                "model_id": model_instance_1.model,
                "generated_response": eden_res_1.get("generated_response", ""),
                "cost": eden_res_1.get("cost", 0.0),
                "tokens_out": self._compter_tokens(eden_res_1.get("generated_response", ""))
            },
            {
                "model_id": model_instance_2.model,
                "generated_response": eden_res_2.get("generated_response", ""),
                "cost": eden_res_2.get("cost", 0.0),
                "tokens_out": self._compter_tokens(eden_res_2.get("generated_response", ""))
            }
        ]

        document = {
            "_id": comparison_oid,
            "comparison_id": comparison_id,
            "user_email": user_email,
            "user_prompt": user_prompt,
            "responses": responses,
            "page": page,
            "tokens_in": tokens_in,
            "total_cost": responses[0]["cost"] + responses[1]["cost"],
            "type": "comparison",
            "created_at": datetime.now(timezone.utc)
        }

        try:
            result = self.crud.db.insert_one(document)
            document["_id"] = str(result.inserted_id)
            return document
        except PyMongoError as e:
            logger.error(f"Erreur MongoDB lors de l'enregistrement de la comparaison pour {user_email} : {type(e).__name__} - {e}")
            raise

    async def lister_prompts_par_modele_et_page(self, email: str, model_id: str, page: str) -> list[dict[str, Any]]:
        prompts = self.crud.obtenir_prompts_par_utilisateur_modele_page(email, model_id, page)
        return self._trier_elements(prompts)

    async def obtenir_prompt_par_id(self, id: str, current_user) -> dict[str, Any] | None:
        prompt = self.crud.obtenir_prompt_par_id(id)
        if not prompt:
            return None
        self.verifier_acces_ressource(prompt, current_user, "access")
        return prompt

    async def lister_prompts_utilisateur(self, user_email: str) -> list[dict[str, Any]]:
        prompts = self.crud.obtenir_prompts_par_utilisateur(user_email)
        return self._trier_elements(prompts)

    async def mettre_a_jour_prompt_par_id(self, id: str, update_data: Any, current_user) -> dict[str, Any] | None:
        prompt = self.crud.obtenir_prompt_par_id(id)
        if not prompt:
            return None
        self.verifier_acces_ressource(prompt, current_user, "update")
        return self.crud.mettre_a_jour_prompt_par_id(id, update_data)

    async def supprimer_prompt_par_id(self, id: str, current_user):
        prompt = self.crud.obtenir_prompt_par_id(id)
        if not prompt:
            return None
        self.verifier_acces_ressource(prompt, current_user, "delete")
        return self.crud.supprimer_prompt_par_id(id)

    async def lister_comparaisons_utilisateur(self, user_email: str) -> list[dict[str, Any]]:
        comparisons = self.crud.obtenir_comparaisons_par_utilisateur(user_email)
        return self._trier_elements(comparisons)

    async def lister_comparaisons_par_page(self, user_email: str, page: str) -> list[dict[str, Any]]:
        """Comparaisons de l'utilisateur pour une page donnée (jamais celles des autres)."""
        comparisons = self.crud.obtenir_comparaisons_par_page(user_email, page)
        return self._trier_elements(comparisons)

    async def obtenir_comparaison_par_id(self, id: str, current_user) -> dict[str, Any] | None:
        comparison = self.crud.obtenir_comparaison_par_id(id)
        if not comparison:
            return None
        self.verifier_acces_ressource(comparison, current_user, "access")
        return comparison

    def _trier_elements(self, items: list[dict]) -> list[dict]:
        if not items:
            return []
        try:
            items.sort(
                key=lambda x: x.get("created_at", {}).get("$date", "")
                if isinstance(x.get("created_at"), dict)
                else str(x.get("created_at", "")),
                reverse=True
            )
        except (KeyError, TypeError, AttributeError) as e:
            logger.error(f"Erreur de tri : {e}")
        return items
