import os
import tempfile

# Must be set before the app is imported: settings are read at import time.
_db_dir = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_db_dir}/test.db"
os.environ["IDEMPOTENCY_BACKEND"] = "memory"
os.environ["WEBHOOK_SECRET"] = "test-secret"
os.environ["CRM_ADAPTER"] = "log"
os.environ["ANTHROPIC_API_KEY"] = ""
