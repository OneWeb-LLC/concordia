# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0
"""Environment-backed language model setup for the protected pilot."""

from __future__ import annotations

import os
from typing import Callable

import numpy as np

from concordia.contrib import language_models
from concordia.contrib.language_models.openai import gpt_model
from concordia.language_model import no_language_model

try:
  from pilot import ai_sdk_gateway_model
except ImportError:  # Vercel app entry uses `import model_setup` from pilot/
  import ai_sdk_gateway_model  # pytype: disable=import-error

_VERCEL_AI_GATEWAY_BASE = "https://ai-gateway.vercel.sh/v1"


def _truthy_env(name: str) -> bool:
  return os.environ.get(name, "").lower() in ("1", "true", "yes")


def _gateway_auth_configured() -> bool:
  if os.environ.get("AI_GATEWAY_API_KEY"):
    return True
  if os.environ.get("VERCEL") == "1":
    return True
  return bool(os.environ.get("VERCEL_OIDC_TOKEN"))


def _gateway_model_id() -> str:
  return os.environ.get("CONCORDIA_MODEL_NAME", "google/gemini-2.0-flash")


def _int_env(name: str, default: int) -> int:
  raw = os.environ.get(name)
  if raw is None or raw.strip() == "":
    return default
  return int(raw)


def _has_api_credentials() -> bool:
  return bool(
      os.environ.get("CONCORDIA_API_KEY")
      or os.environ.get("GOOGLE_API_KEY")
      or os.environ.get("OPENAI_API_KEY")
      or _gateway_auth_configured()
  )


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

  if _gateway_auth_configured():
    model_id = _gateway_model_id()
    use_sdk = not _truthy_env("CONCORDIA_PILOT_OPENAI_CLIENT")
    if use_sdk:
      model = ai_sdk_gateway_model.AiSdkGatewayLanguageModel(model_id)
    else:
      gateway_key = os.environ.get("AI_GATEWAY_API_KEY") or os.environ.get(
          "VERCEL_OIDC_TOKEN", ""
      )
      api_base = os.environ.get("OPENAI_API_BASE", _VERCEL_AI_GATEWAY_BASE)
      model_name = os.environ.get(
          "CONCORDIA_MODEL_NAME", "google/gemini-2.0-flash"
      )
      model = gpt_model.GptLanguageModel(
          model_name=model_name,
          api_key=gateway_key,
          api_base=api_base,
      )
    embedder = lambda text: np.ones(8, dtype=np.float32)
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
        "CONCORDIA_API_KEY, GOOGLE_API_KEY, OPENAI_API_KEY, or "
        "AI_GATEWAY_API_KEY must be set."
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
  gateway = _gateway_auth_configured()
  sdk = gateway and not _truthy_env("CONCORDIA_PILOT_OPENAI_CLIENT")
  default_type = (
      "vercel ai sdk (gateway)"
      if sdk
      else (
          "openai (vercel gateway)"
          if gateway
          else os.environ.get("CONCORDIA_API_TYPE", "google_aistudio")
      )
  )
  default_model = (
      _gateway_model_id()
      if gateway
      else os.environ.get("CONCORDIA_MODEL_NAME", "gemini-2.0-flash")
  )
  return {
      "mock_mode": mock,
      "api_type": default_type,
      "model_name": os.environ.get("CONCORDIA_MODEL_NAME", default_model),
      "api_key_configured": _has_api_credentials() or mock,
      "python": os.environ.get("VERCEL_PY_VERSION", "3.12"),
  }