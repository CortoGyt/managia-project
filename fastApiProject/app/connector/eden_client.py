
import os
import asyncio
import httpx
from typing import Optional, Dict, Any, List
from fastApiProject.app.core.logger import get_logger

async def edenai_post_with_retry(url, headers, payload, max_retries=5, backoff=2):
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code < 400:
                    return resp
        except httpx.RequestError:
            pass
        await asyncio.sleep(backoff ** attempt)
    raise RuntimeError("EdenAI unreachable after retries")

logger = get_logger(__name__)

class EdenAIClient:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("EDEN_API_KEY")
        if not self.api_key:
            raise ValueError("EdenAI API key is required.")

    @property
    def _headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _recursive_find_cost(self, data: Any) -> float:
        """Recursively search JSON for the first 'cost' value > 0."""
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

    def _extract_video_url(self, data: Dict, provider: str) -> Optional[str]:
        """Recursively search for any key containing a video URL."""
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

    async def call_factory_model(self, ai_model_instance, prompt: str) -> Dict[str, Any]:
        payload = ai_model_instance.build_payload(prompt)
        url = ai_model_instance.endpoint
        provider = ai_model_instance.provider

        logger.debug(f"Sending request to: {url} (provider: {provider})")

        response = await edenai_post_with_retry(url, self._headers, payload)
        data = response.json()

        class_name = ai_model_instance.__class__.__name__.lower()
        logger.debug(f"EdenAI response received. Class: {class_name}, Provider: {provider}")

        extracted_cost = self._recursive_find_cost(data)

        # --- LOGIQUE TEXTE (The part usually missing for empty strings) ---
        if "text" in class_name:
            logger.info(f"🔍 TEXT MODEL - Provider: {provider}, Model: {ai_model_instance.model}")
            logger.info(f"   Full EdenAI response keys: {list(data.keys())}")

            # Check if provider returned error
            provider_data = data.get(provider, {})
            logger.info(f"   Provider '{provider}' data keys: {list(provider_data.keys()) if isinstance(provider_data, dict) else 'NOT A DICT'}")

            if isinstance(provider_data, dict) and provider_data.get("error"):
                error_msg = provider_data.get("error")
                logger.error(f"   ❌ EdenAI ERROR from {provider}: {error_msg}")
                logger.error(f"   Full error response: {provider_data}")
                return {
                    "generated_response": "",
                    "cost": extracted_cost,
                    "error": error_msg
                }

            generated_text = provider_data.get("generated_text", "")
            logger.info(f"   generated_text from provider: '{generated_text[:50] if generated_text else 'EMPTY'}'")

            # If not there, try common nested structures
            if not generated_text:
                generated_text = data.get("generated_text", "")
                logger.info(f"   Fallback to root generated_text: '{generated_text[:50] if generated_text else 'EMPTY'}'")

            if not generated_text:
                logger.warning(f"   ⚠️ NO TEXT FOUND - Searching all keys in response...")
                for key, value in data.items():
                    if isinstance(value, dict):
                        logger.info(f"      Key '{key}' has keys: {list(value.keys())}")
                    elif isinstance(value, str) and value:
                        logger.info(f"      Key '{key}' has value: {value[:50]}")

            logger.info(f"   ✓ Returning generated_response: '{generated_text[:80] if generated_text else 'EMPTY'}'")
            return {
                "generated_response": generated_text,
                "cost": extracted_cost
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
                            if k in d and d[k]:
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

            logger.debug(f"Image generation result: image_url={img_url}, cost={extracted_cost}")
            return {"image_url": img_url, "cost": extracted_cost}

        # Fallback return
        return {"data": data, "cost": extracted_cost}

    async def wait_for_video(self, public_id: str, provider: str) -> tuple[Optional[str], float]:
        """Poll EdenAI until video generation completes. Returns (url, cost)."""
        url = f"https://api.edenai.run/v2/video/generation_async/{public_id}"

        async with httpx.AsyncClient(timeout=None) as client:
            for i in range(90): # Max 30 minutes (90 * 20s)
                await asyncio.sleep(20)
                res = await client.get(url, headers=self._headers)
                status_data = res.json()

                status = status_data.get("status")
                logger.debug(f"Polling attempt {i+1} - Status: {status}")

                # Check for errors in the results (even when status == "finished")
                results = status_data.get("results", {})
                if results and isinstance(results, dict):
                    for provider_key, provider_result in results.items():
                        if isinstance(provider_result, dict):
                            # Check for error in the result
                            if provider_result.get("error"):
                                error_msg = provider_result.get("error", "Unknown error")
                                logger.error(f"Error in EdenAI results: {error_msg}")
                                final_cost = self._recursive_find_cost(status_data)
                                return None, final_cost
                            if provider_result.get("final_status") == "failed":
                                error_msg = provider_result.get("error", "Generation failed")
                                logger.error(f"Provider returned failed status: {error_msg}")
                                final_cost = self._recursive_find_cost(status_data)
                                return None, final_cost

                if status == "finished":
                    video_url = self._extract_video_url(status_data, provider)

                    final_cost = self._recursive_find_cost(status_data)

                    if video_url == "FAILED_INTERNAL":
                        return None, final_cost

                    if video_url:
                        logger.info(f"Video generation complete. Final cost: {final_cost}")
                        return video_url, final_cost

                    logger.debug("Status finished but URL not yet available (S3 latency).")

                elif status == "failed":
                    final_cost = self._recursive_find_cost(status_data)
                    return None, final_cost

            return None, 0.0
