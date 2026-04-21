# run test : PYTHONPATH=fastApiProject python3 -m pytest fastApiProject/unit_tests/test_eden_client_network.py -v
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from fastApiProject.app.connector.eden_client import EdenAIClient
import pytest
from unittest.mock import patch
import httpx
import asyncio

class MockModel:
    endpoint = "http://fake-edenai-endpoint"
    provider = "mock"
    def build_payload(self, prompt):
        return {"prompt": prompt}


@pytest.mark.asyncio
async def test_edenai_network_down_error():
    client = EdenAIClient(api_key="fake")
    with patch("httpx.AsyncClient.post", side_effect=httpx.RequestError("fail", request=None)):
        with pytest.raises(RuntimeError, match="EdenAI unreachable after retries"):
            await client.call_factory_model(MockModel(), "prompt")


@pytest.mark.asyncio
async def test_edenai_reconnect_success_after_failure():
    client = EdenAIClient(api_key="fake")
    # First, simulate network down
    with patch("httpx.AsyncClient.post", side_effect=httpx.RequestError("fail", request=None)):
        with pytest.raises(RuntimeError, match="EdenAI unreachable after retries"):
            await client.call_factory_model(MockModel(), "prompt")
    # Now, simulate network restored
    class Resp:
        def __init__(self):
            self.status_code = 200
        def json(self):
            return {"result": "ok"}
    with patch("httpx.AsyncClient.post", return_value=Resp()):
        result = await client.call_factory_model(MockModel(), "prompt")
        assert result == {"result": "ok", "cost": 0.0}
