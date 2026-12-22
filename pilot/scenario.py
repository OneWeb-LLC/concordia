# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0
"""Synthetic two-character kitchen dialogue for bounded Concordia pilot runs."""

from __future__ import annotations

from typing import Any

from concordia.environment.engines import sequential
from concordia.prefabs.entity import minimal as minimal_entity
from concordia.prefabs.game_master import dialogic as dialogic_gm
from concordia.prefabs.game_master import (
    formative_memories_initializer as formative_memories_initializer_gm,
)
from concordia.prefabs.simulation import generic as simulation
from concordia.typing import prefab as prefab_lib
from concordia.utils import structured_logging

_PLAYER_ALICE = "Alice"
_PLAYER_BOB = "Bob"
_GM_NAME = "conversation rules"

_PREMISE = (
    "Alice and Bob are in a shared test kitchen evaluating Concordia. "
    "They speak briefly and propose one synthetic snack experiment."
)


def _prefab_registry() -> dict[str, prefab_lib.Prefab]:
  return {
      "minimal__Entity": minimal_entity.Entity(),
      "dialogic__GameMaster": dialogic_gm.GameMaster(),
      "formative_memories_initializer__GameMaster": (
          formative_memories_initializer_gm.GameMaster()
      ),
  }


def create_config(*, max_steps: int = 2) -> prefab_lib.Config:
  """Build a minimal sequential scenario: initializer, dialogic GM, two players."""
  shared = [
      "This is a synthetic pilot scenario for engineering evaluation only.",
      "No real people or private data are involved.",
      _PREMISE,
  ]
  player_memories = {
      _PLAYER_ALICE: [
          (
              f"{_PLAYER_ALICE} is a curious cook who wants to test whether"
              " two generative agents can coordinate a tiny recipe change."
          ),
          (
              f"{_PLAYER_ALICE} prefers clear, short statements and remembers"
              " what Bob said on the previous turn."
          ),
      ],
      _PLAYER_BOB: [
          (
              f"{_PLAYER_BOB} is a pragmatic sous-chef who grounds suggestions"
              " in what is physically plausible in the test kitchen."
          ),
          (
              f"{_PLAYER_BOB} listens to Alice, then proposes a concrete next"
              " step or politely declines if it is unsafe."
          ),
      ],
  }
  instances: list[prefab_lib.InstanceConfig] = [
      prefab_lib.InstanceConfig(
          prefab="minimal__Entity",
          role=prefab_lib.Role.ENTITY,
          params={
              "name": _PLAYER_ALICE,
              "goal": "Propose one small snack experiment and respond to Bob.",
          },
      ),
      prefab_lib.InstanceConfig(
          prefab="minimal__Entity",
          role=prefab_lib.Role.ENTITY,
          params={
              "name": _PLAYER_BOB,
              "goal": "Adjudicate feasibility and agree on a single outcome.",
          },
      ),
      prefab_lib.InstanceConfig(
          prefab="formative_memories_initializer__GameMaster",
          role=prefab_lib.Role.INITIALIZER,
          params={
              "name": "initial setup",
              "next_game_master_name": _GM_NAME,
              "shared_memories": shared,
              "player_specific_memories": player_memories,
              "player_specific_context": {
                  name: "\n\n".join(chunks)
                  for name, chunks in player_memories.items()
              },
          },
      ),
      prefab_lib.InstanceConfig(
          prefab="dialogic__GameMaster",
          role=prefab_lib.Role.GAME_MASTER,
          params={
              "name": _GM_NAME,
              "next_game_master_name": _GM_NAME,
              "acting_order": "fixed",
              "can_terminate_simulation": True,
          },
      ),
  ]
  return prefab_lib.Config(
      default_premise=_PREMISE,
      default_max_steps=max_steps,
      prefabs=_prefab_registry(),
      instances=instances,
  )


def _memory_snippets(
    checkpoint: dict[str, Any] | None, entity_name: str, *, limit: int = 5
) -> list[str]:
  if not checkpoint:
    return []
  entities = checkpoint.get("entities") or {}
  block = entities.get(entity_name) or {}
  memory = block.get("memory") or block.get("components", {}).get("memory")
  if isinstance(memory, dict):
    chunks = memory.get("state") or memory.get("text") or []
    if isinstance(chunks, str):
      return [chunks[:500]]
    if isinstance(chunks, list):
      out = [str(x)[:500] for x in chunks[-limit:]]
      return out
  return []


def summarize_log(
    sim_log: structured_logging.SimulationLog,
    checkpoint: dict[str, Any] | None,
) -> dict[str, Any]:
  """Turn a SimulationLog into JSON-safe pilot output."""
  interface = structured_logging.AIAgentLogInterface(sim_log)
  overview = interface.get_overview()
  actions: list[dict[str, Any]] = []
  for name in overview["entities"]:
    for action in interface.get_entity_actions(name):
      text = (action.get("action") or "").strip()
      if text:
        actions.append(
            {
                "step": action.get("step"),
                "entity": name,
                "action": text[:4000],
            }
        )
  actions.sort(key=lambda row: (row.get("step") or 0, row.get("entity") or ""))

  observations = [
      {
          "step": entry.step,
          "entity": entry.entity_name,
          "summary": (entry.summary or "")[:2000],
      }
      for entry in sim_log.entries
      if entry.entry_type == "observation"
  ][:20]

  return {
      "premise": _PREMISE,
      "players": [_PLAYER_ALICE, _PLAYER_BOB],
      "game_master": _GM_NAME,
      "total_steps": overview.get("total_steps"),
      "character_actions": actions,
      "observations": observations,
      "memory": {
          _PLAYER_ALICE: _memory_snippets(checkpoint, _PLAYER_ALICE),
          _PLAYER_BOB: _memory_snippets(checkpoint, _PLAYER_BOB),
      },
  }


def run_bounded(
    model,
    embedder,
    *,
    max_steps: int,
    max_llm_calls: int,
) -> dict[str, Any]:
  """Run the pilot scenario through the real Concordia engine."""
  from concordia.language_model import call_limit_wrapper

  limited = call_limit_wrapper.CallLimitLanguageModel(
      model, max_calls=max_llm_calls
  )
  engine = sequential.Sequential()
  config = create_config(max_steps=max_steps)
  sim = simulation.Simulation(
      config=config,
      model=limited,
      embedder=embedder,
      engine=engine,
  )
  checkpoint_holder: dict[str, Any] = {}

  def capture(checkpoint: dict[str, Any]) -> None:
    checkpoint_holder.clear()
    checkpoint_holder.update(checkpoint)

  capture(sim.make_checkpoint_data())
  sim_log = sim.play(max_steps=max_steps, get_state_callback=capture)
  capture(sim.make_checkpoint_data())
  summary = summarize_log(sim_log, checkpoint_holder or None)
  summary["llm_calls"] = limited._calls  # pylint: disable=protected-access
  return summary