# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0
"""Concordia LanguageModel backed by the Vercel AI SDK for Python (`ai`)."""

from __future__ import annotations

import asyncio
import concurrent.futures
from collections.abc import Collection, Mapping, Sequence
from typing import override

from concordia.language_model import language_model

_MAX_MULTIPLE_CHOICE_ATTEMPTS = 20


def _run_coroutine(coro):
  """Run async AI SDK calls from Concordia's synchronous engine loop."""
  try:
    asyncio.get_running_loop()
  except RuntimeError:
    return asyncio.run(coro)
  with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
    return pool.submit(asyncio.run, coro).result()


def _messages_for_prompt(prompt: str, *, system: str | None) -> list:
  import ai

  messages = []
  if system:
    messages.append(ai.system_message(system))
  messages.extend(
      [
          ai.user_message(
              "Question: Is Jake a turtle?\nAnswer: Jake is ",
          ),
          ai.assistant_message("not a turtle."),
          ai.user_message(
              "Question: What is Priya doing right now?\nAnswer: Priya is "
              "currently ",
          ),
          ai.assistant_message("sleeping."),
          ai.user_message(prompt),
      ]
  )
  return messages


class AiSdkGatewayLanguageModel(language_model.LanguageModel):
  """Routes inference through Vercel AI Gateway via the official Python SDK."""

  def __init__(self, model_id: str) -> None:
    import ai

    self._model_id = model_id
    self._model = ai.get_model(model_id)

  @staticmethod
  def _system_instruction() -> str:
    return (
        "You always continue input provided by the user and you never "
        "repeat what the user already said."
    )

  def _generate_text(self, prompt: str, *, max_tokens: int) -> str:
    import ai

    params = ai.InferenceRequestParams(
        output=ai.OutputParams(max_tokens=max_tokens),
    )
    message = _run_coroutine(
        ai.generate(
            self._model,
            _messages_for_prompt(
                prompt, system=self._system_instruction()
            ),
            params=params,
        )
    )
    text = message.text
    if not text:
      raise language_model.InvalidResponseError(
          "AI SDK gateway returned an empty text response."
      )
    return text

  @override
  def sample_text(
      self,
      prompt: str,
      *,
      max_tokens: int = language_model.DEFAULT_MAX_TOKENS,
      terminators: Collection[str] = language_model.DEFAULT_TERMINATORS,
      temperature: float = language_model.DEFAULT_TEMPERATURE,
      top_p: float = language_model.DEFAULT_TOP_P,
      top_k: int = language_model.DEFAULT_TOP_K,
      timeout: float = language_model.DEFAULT_TIMEOUT_SECONDS,
      seed: int | None = None,
  ) -> str:
    del terminators, temperature, top_p, top_k, timeout, seed
    return self._generate_text(prompt, max_tokens=max_tokens)

  @override
  def sample_choice(
      self,
      prompt: str,
      responses: Sequence[str],
      *,
      seed: int | None = None,
  ) -> tuple[int, str, Mapping[str, object]]:
    del seed
    choice_prompt = (
        prompt
        + "\nRespond EXACTLY with one of the following strings:\n"
        + "\n".join(responses)
        + "."
    )
    answer = ""
    for _ in range(_MAX_MULTIPLE_CHOICE_ATTEMPTS):
      answer = self._generate_text(
          choice_prompt,
          max_tokens=language_model.DEFAULT_MAX_TOKENS,
      )
      try:
        idx = responses.index(answer.strip())
      except ValueError:
        continue
      return idx, responses[idx], {}
    raise language_model.InvalidResponseError(
        f"Too many multiple choice attempts. Last extracted answer: {answer!r}"
    )