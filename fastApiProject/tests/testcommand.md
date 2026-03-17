cd fastApiProject

# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run all tests
pytest tests/

# Run specific module
pytest tests/test_auth.py -v

# Run by marker
pytest -m auth          # Only auth tests
pytest -m "not performance"  # Skip performance tests

# With coverage
pytest --cov=app tests/

# run all tests
cd /home/managia/AI-Education-Suite && docker compose -f docker-compose.test.yml exec fastapi python -m pytest /fastApiProject/tests/ -v

# Run test by test (test_****)
docker compose -f docker-compose.test.yml exec fastapi python -m pytest /fastApiProject/tests/test_auth.py -v