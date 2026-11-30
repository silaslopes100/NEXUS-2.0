"""Entrada da função Python na Vercel: /api/* -> app do Console."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from console.app import app  # noqa: E402,F401
