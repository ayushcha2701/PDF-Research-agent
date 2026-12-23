import os

# Tests use fake LLMs, so their runs must not be sent to Langfuse as real traces.
# This file is loaded by pytest before any test, so the switch is set in time.
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"

# app.core.config requires these settings at import time. Dummy values let the tests
# run on a fresh clone with no .env file (and never touch real keys or services).
DUMMY_SETTINGS = {
    "APP_NAME": "test",
    "ENVIRONMENT": "test",
    "LLM_PROVIDER": "test",
    "LLM_MODEL": "test-model",
    "LLM_BASE_URL": "http://127.0.0.1:1/v1",
    "LLM_TIMEOUT": "5",
    "EMBEDDING_BASE_URL": "http://127.0.0.1:1/v1",
    "EMBEDDING_MODEL": "test-embedding",
    "MAX_AGENT_STEPS": "5",
    "API_KEY": "test-key",
    "LANGFUSE_PUBLIC_KEY": "pk-test",
    "LANGFUSE_SECRET_KEY": "sk-test",
    "LANGFUSE_BASE_URL": "http://127.0.0.1:1",
    "JWT_SECRET": "test-secret-for-unit-tests-0123456789abcdef",
}
for name, value in DUMMY_SETTINGS.items():
    os.environ.setdefault(name, value)
