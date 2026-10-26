import asyncio
import os
from typing import Any

import httpx
from app.core.exceptions import ExternalServiceException
from app.core.logger import get_logger


logger = get_logger(__name__)


async def edenai_post_with_retry(url, headers, payload, max_retries=5, backoff=2):
    """POST vers EdenAI avec nouvelles tentatives.

    Réessaie uniquement les erreurs temporaires (réseau, 429, 5xx). Une erreur 4xx
    (clé invalide, crédit épuisé, requête refusée) ne se corrige pas en réessayant :
    elle est remontée tout de suite. Chaque échec est journalisé avec son statut et
    le début de la réponse, pour que la cause réelle soit visible dans les logs.
    Lève ExternalServiceException (503) quand le fournisseur reste inutilisable.
    """
    derniere_cause = "aucune réponse"
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code < 400:
                return resp
            derniere_cause = f"HTTP {resp.status_code} : {resp.text[:300]}"
            logger.warning(f"[EDENAI] Tentative {attempt + 1}/{max_retries} échouée sur {url} : {derniere_cause}")
            if resp.status_code < 500 and resp.status_code != 429:
                break
        except httpx.RequestError as e:
            derniere_cause = f"{type(e).__name__} : {e}"
            logger.warning(f"[EDENAI] Tentative {attempt + 1}/{max_retries} échouée sur {url} : {derniere_cause}")
        if attempt < max_retries - 1:
            await asyncio.sleep(backoff**attempt)
    logger.error(f"[EDENAI] Abandon sur {url} : {derniere_cause}")
    raise ExternalServiceException("EdenAI", log_details=derniere_cause)


class EdenAIClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("EDEN_API_KEY")
        if not self.api_key:
            raise ValueError("La clé API EdenAI est requise.")

    @property
    def _headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _recursive_find_cost(self, data: Any) -> float:
        """Recherche récursivement dans le JSON la première valeur 'cost' > 0."""
        if isinstance(data, dict):
            if "cost" in data and data["cost"] is not None:
                try:
                    val = float(data["cost"])
                    if val > 0: return val
                except (ValueError, TypeError):
                    pass
            for v in data.values():
                res = self._recursive_find_cost(v)
                if res > 0: return res
        elif isinstance(data, list):
            for item in data:
                res = self._recursive_find_cost(item)
                if res > 0: return res
        return 0.0

    def _cost_present(self, data: Any) -> bool:
        """Indique si la réponse du fournisseur contient une valeur « cost » numérique (même égale à 0).

        Sert à distinguer un coût de 0 renvoyé par le fournisseur d'un coût absent de la réponse.
        """
        if isinstance(data, dict):
            if "cost" in data and data["cost"] is not None:
                try:
                    float(data["cost"])
                    return True
                except (ValueError, TypeError):
                    pass
            for v in data.values():
                if self._cost_present(v):
                    return True
        elif isinstance(data, list):
            for item in data:
                if self._cost_present(item):
                    return True
        return False

    def _extract_video_url(self, data: dict, provider: str) -> str | None:
        """Recherche récursivement toute clé contenant une URL de vidéo."""
        def find_vid(d):
            if isinstance(d, dict):
                for k in ["video_resource_url", "video_url", "resource_url"]:
                    if d.get(k): return d[k]
                for v in d.values():
                    res = find_vid(v)
                    if res: return res
            elif isinstance(d, list):
                for i in d:
                    res = find_vid(i)
                    if res: return res
            return None

        return find_vid(data)

    # --- CŒUR DU CLIENT ---

    async def call_factory_model(self, ai_model_instance, prompt: str) -> dict[str, Any]:
        payload = ai_model_instance.build_payload(prompt)
        url = ai_model_instance.endpoint
        provider = ai_model_instance.provider

        logger.debug(f"Envoi de la requête à : {url} (fournisseur : {provider})")

        response = await edenai_post_with_retry(url, self._headers, payload)
        try:
            data = response.json()
        except ValueError as e:
            cause = f"réponse non JSON (HTTP {response.status_code}) : {response.text[:300]}"
            logger.error(f"[EDENAI] {cause} sur {url}")
            raise ExternalServiceException("EdenAI", log_details=cause) from e

        class_name = ai_model_instance.__class__.__name__.lower()
        logger.debug(f"Réponse EdenAI reçue. Classe : {class_name}, Fournisseur : {provider}")

        extracted_cost = self._recursive_find_cost(data)
        cost_found = self._cost_present(data)

        # --- LOGIQUE TEXTE (la partie souvent manquante pour les chaînes vides) ---
        if "text" in class_name:
            logger.info(f"[TEXT_MODEL] Fournisseur : {provider}, Modèle : {ai_model_instance.model}")
            logger.info(f"   Clés complètes de la réponse EdenAI : {list(data.keys())}")

            # Vérifie si le fournisseur a renvoyé une erreur
            provider_data = data.get(provider, {})
            logger.info(f"   Clés des données du fournisseur '{provider}' : {list(provider_data.keys()) if isinstance(provider_data, dict) else 'PAS UN DICT'}")

            if isinstance(provider_data, dict) and provider_data.get("error"):
                error_msg = provider_data.get("error")
                logger.error(f"   [ERREUR] ERREUR EdenAI depuis {provider} : {error_msg}")
                logger.error(f"   Réponse d'erreur complète : {provider_data}")
                return {
                    "generated_response": "",
                    "cost": extracted_cost,
                    "cost_found": cost_found,
                    "error": error_msg
                }

            generated_text = provider_data.get("generated_text", "")
            logger.info(f"   generated_text depuis le fournisseur : '{generated_text[:50] if generated_text else 'VIDE'}'")

            # Si absent, tente les structures imbriquées courantes
            if not generated_text:
                generated_text = data.get("generated_text", "")
                logger.info(f"   Repli sur generated_text à la racine : '{generated_text[:50] if generated_text else 'VIDE'}'")

            if not generated_text:
                logger.warning("   [AVERTISSEMENT] AUCUN TEXTE TROUVÉ - Recherche dans toutes les clés de la réponse...")
                for key, value in data.items():
                    if isinstance(value, dict):
                        logger.info(f"      La clé '{key}' a les clés : {list(value.keys())}")
                    elif isinstance(value, str) and value:
                        logger.info(f"      La clé '{key}' a pour valeur : {value[:50]}")

            logger.info(f"   [OK] Renvoi de generated_response : '{generated_text[:80] if generated_text else 'VIDE'}'")
            return {
                "generated_response": generated_text,
                "cost": extracted_cost,
                "cost_found": cost_found
            }

        # --- LOGIQUE IMAGE ---
        if "image" in class_name:
            def find_items(d):
                if isinstance(d, dict):
                    if "items" in d: return d["items"]
                    for v in d.values():
                        res = find_items(v)
                        if res: return res
                return []

            items = find_items(data)
            img_url = None
            if items and len(items) > 0:
                img_url = items[0].get("image_resource_url") or items[0].get("image_url") or items[0].get("url")

            if not img_url:
                img_url = data.get("image_resource_url") or data.get("image_url")

            if not img_url:
                def find_image_url(d):
                    if isinstance(d, dict):
                        for k in ["image_resource_url", "image_url", "url"]:
                            if d.get(k):
                                return d[k]
                        for v in d.values():
                            res = find_image_url(v)
                            if res: return res
                    elif isinstance(d, list):
                        for item in d:
                            res = find_image_url(item)
                            if res: return res
                    return None

                img_url = find_image_url(data)

            logger.debug(f"Résultat de la génération d'image : image_url={img_url}, cost={extracted_cost}")
            return {"image_url": img_url, "cost": extracted_cost, "cost_found": cost_found}

        # Renvoi de repli
        return {"data": data, "cost": extracted_cost, "cost_found": cost_found}

    def _interpreter_statut_video(self, status_data: dict, provider: str) -> tuple[str, str | None, float]:
        """Traduit la réponse de suivi d'EdenAI en (état, url, coût).

        États : "termine" (url disponible), "echec" (url vide), "en_cours" (rien de définitif, y compris un
        statut terminé dont l'URL n'est pas encore disponible).
        """
        status = status_data.get("status")

        # Vérifie la présence d'erreurs dans les résultats (même quand status == "finished")
        results = status_data.get("results", {})
        if results and isinstance(results, dict):
            for provider_result in results.values():
                if isinstance(provider_result, dict):
                    # Vérifie la présence d'une erreur dans le résultat
                    if provider_result.get("error"):
                        error_msg = provider_result.get("error", "Erreur inconnue")
                        logger.error(f"Erreur dans les résultats EdenAI : {error_msg}")
                        return "echec", None, self._recursive_find_cost(status_data)
                    if provider_result.get("final_status") == "failed":
                        error_msg = provider_result.get("error", "Échec de la génération")
                        logger.error(f"Le fournisseur a renvoyé un statut d'échec : {error_msg}")
                        return "echec", None, self._recursive_find_cost(status_data)

        if status == "finished":
            video_url = self._extract_video_url(status_data, provider)
            final_cost = self._recursive_find_cost(status_data)

            if video_url == "FAILED_INTERNAL":
                return "echec", None, final_cost

            if video_url:
                logger.info(f"Génération de vidéo terminée. Coût final : {final_cost}")
                return "termine", video_url, final_cost

            logger.debug("Statut terminé mais URL pas encore disponible (latence S3).")
            return "en_cours", None, 0.0

        if status == "failed":
            return "echec", None, self._recursive_find_cost(status_data)

        return "en_cours", None, 0.0

    async def wait_for_video(self, public_id: str, provider: str) -> tuple[str | None, float]:
        """Interroge EdenAI jusqu'à ce que la génération de vidéo soit terminée. Renvoie (url, cost).

        L'URL vaut None si la génération a échoué. Si la vidéo n'est pas terminée au bout de 30 minutes,
        lève TimeoutError : on ne sait pas si elle a échoué, la réservation reste ouverte et la tâche de
        rattrapage réglera la question.
        """
        url = f"https://api.edenai.run/v2/video/generation_async/{public_id}"

        async with httpx.AsyncClient(timeout=30) as client:
            for i in range(90): # Maximum 30 minutes (90 * 20s)
                await asyncio.sleep(20)
                try:
                    res = await client.get(url, headers=self._headers)
                    status_data = res.json()
                except (httpx.HTTPError, ValueError) as e:
                    logger.warning(f"Interrogation {i+1} de la vidéo {public_id} impossible : {type(e).__name__} - {e}")
                    continue
                logger.debug(f"Interrogation, tentative {i+1} - Statut : {status_data.get('status')}")

                etat, video_url, final_cost = self._interpreter_statut_video(status_data, provider)
                if etat == "termine":
                    return video_url, final_cost
                if etat == "echec":
                    return None, final_cost

        raise TimeoutError(f"La vidéo {public_id} n'est pas terminée après 30 minutes")

    async def check_video_status(self, public_id: str, provider: str) -> tuple[str, str | None, float]:
        """Interroge EdenAI une seule fois. Renvoie (état, url, coût) avec l'état « termine », « echec »,
        « en_cours » ou « inconnu » (EdenAI injoignable ou réponse illisible). Sert à la tâche de rattrapage."""
        url = f"https://api.edenai.run/v2/video/generation_async/{public_id}"
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                res = await client.get(url, headers=self._headers)
                status_data = res.json()
        except (httpx.HTTPError, ValueError) as e:
            logger.warning(f"Suivi de la vidéo {public_id} impossible : {type(e).__name__} - {e}")
            return "inconnu", None, 0.0
        if not isinstance(status_data, dict):
            return "inconnu", None, 0.0
        return self._interpreter_statut_video(status_data, provider)
