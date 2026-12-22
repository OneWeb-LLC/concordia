# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0
"""Environment-backed language model setup for the protected pilot."""

from __future__ import annotations

import os
from typing import Callable

import numpy as np

from concordia.contrib import language_models
from concordia.language_model import no_language_model


def _int_env(name: str, default: int) -> int:
  raw = os.environ.get(name)
  if raw is None or raw.strip() == "":
    return default
  return int(raw)


def pilot_limits() -> dict[str, int]:
  return {
      "max_steps": min(_int_env("CONCORDIA_PILOT_MAX_STEPS", 2), 4),
      "max_llm_calls": min(_int_env("CONCORDIA_PILOT_MAX_LLM_CALLS", 40), 120),
  }


def build_model_and_embedder() -> tuple[object, Callable[[str], np.ndarray]]:
  """Return (model, embedder). Requires API key unless mock mode is enabled."""
  if os.environ.get("CONCORDIA_PILOT_MOCK", "").lower() in ("1", "true", "yes"):
    model = no_language_model.NoLanguageModel()
    embedder = lambda _: np.ones(8, dtype=np.float32)
    return model, embedder

  openai_key = os.environ.get("OPENAI_API_KEY")
  google_key = os.environ.get("CONCORDIA_API_KEY") or os.environ.get(
      "GOOGLE_API_KEY"
  )
  default_type = "openai" if openai_key and not google_key else "google_aistudio"
  api_type = os.environ.get("CONCORDIA_API_TYPE", default_type)
  default_model = (
      "gpt-4o-mini" if api_type == "openai" else "gemini-2.0-flash"
  )
  model_name = os.environ.get("CONCORDIA_MODEL_NAME", default_model)
  api_key = google_key or openai_key
  if not api_key:
    raise RuntimeError(
        "CONCORDIA_API_KEY, GOOGLE_API_KEY, or OPENAI_API_KEY must be set."
    )

  model = language_models.language_model_setup(
      api_type=api_type,
      model_name=model_name,
      api_key=api_key,
      disable_language_model=False,
  )
  embedder = lambda text: np.ones(8, dtype=np.float32)
  return model, embedder


def model_status() -> dict[str, str | bool]:
  mock = os.environ.get("CONCORDIA_PILOT_MOCK", "").lower() in (
      "1",
      "true",
      "yes",
  )
  has_key = bool(
      os.environ.get("CONCORDIA_API_KEY")
      or os.environ.get("GOOGLE_API_KEY")
      or os.environ.get("OPENAI_API_KEY")
  )
  return {
      "mock_mode": mock,
      "api_type": os.environ.get("CONCORDIA_API_TYPE", "google_aistudio"),
      "model_name": os.environ.get(
          "CONCORDIA_MODEL_NAME", "gemini-2.0-flash"
      ),
      "api_key_configured": has_key or mock,
      "python": os.environ.get("VERCEL_PY_VERSION", "3.12"),
  }