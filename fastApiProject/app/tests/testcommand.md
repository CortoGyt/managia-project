# Canonical: faire tourner un single endpoint test (container path, always works)
docker compose -f docker-compose.test.yml exec fastapi python -m pytest /fastApiProject/app/tests/test_endpoint/test_auth_endpoints.py -v

# If running inside the container, from /fastApiProject:
python -m pytest app/tests/test_endpoint/test_auth_endpoints.py -v
