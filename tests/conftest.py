"""Keep tests hermetic: no real key, no network, no reliance on a local .env."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-api03-" + "t" * 80)
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:8000")
