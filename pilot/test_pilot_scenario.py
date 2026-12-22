# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0

import os

import numpy as np
import pytest

from concordia.language_model import no_language_model
from pilot import scenario


@pytest.fixture(autouse=True)
def _mock_env(monkeypatch):
  monkeypatch.setenv("CONCORDIA_PILOT_MOCK", "1")


def test_create_config_has_two_players_and_gm():
  config = scenario.create_config(max_steps=1)
  names = [i.params.get("name") for i in config.instances]
  assert "Alice" in names
  assert "Bob" in names
  assert "conversation rules" in names


def test_run_bounded_mock_engine():
  model = no_language_model.NoLanguageModel()
  embedder = lambda _: np.ones(4, dtype=np.float32)
  summary = scenario.run_bounded(
      model, embedder, max_steps=1, max_llm_calls=50
  )
  assert summary["game_master"] == "conversation rules"
  assert summary["total_steps"] is not None
  assert "llm_calls" in summary


def test_model_setup_mock():
  os.environ["CONCORDIA_PILOT_MOCK"] = "1"
  from pilot import model_setup as ms

  model, _ = ms.build_model_and_embedder()
  assert isinstance(model, no_language_model.NoLanguageModel)