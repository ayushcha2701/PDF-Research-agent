import os

# Tests use fake LLMs, so their runs must not be sent to Langfuse as real traces.
# This file is loaded by pytest before any test, so the switch is set in time.
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
