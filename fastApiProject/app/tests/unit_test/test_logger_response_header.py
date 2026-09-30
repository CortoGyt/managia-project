import pytest

from fastApiProject.app.core.logger import request_id_var


@pytest.mark.asyncio
async def test():
    token = request_id_var.set("abc-123")
    print(request_id_var.get())  # abc-123
    request_id_var.reset(token)
    print(request_id_var.get())  # -

# lancer avec la commande suivante :
# docker exec -it -w /fastApiProject api pytest unit_tests/test_logger_response_header.py -v
