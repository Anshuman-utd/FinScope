import asyncio
import json
from typing import TypeVar

import groq
from groq import AsyncGroq
from pydantic import BaseModel, ValidationError

from app.core.config import Settings

T = TypeVar("T", bound=BaseModel)


class AIError(Exception):
    pass


class GroqProvider:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.before_call = None
        self.client = AsyncGroq(
            api_key=settings.groq_api_key.get_secret_value() or "not-configured",
            timeout=settings.llm_timeout,
            max_retries=0,
        )

    async def close(self):
        await self.client.close()

    async def completion(self, messages: list[dict], budget: dict, **options) -> dict:
        if not self.settings.groq_api_key.get_secret_value():
            raise AIError("Configure GROQ_API_KEY before running research")
        if budget["calls"] >= self.settings.llm_max_calls:
            raise AIError("Research reached its LLM call budget")
        remaining = self.settings.llm_token_budget - budget["tokens"]
        # Reserve the full output and a conservative input estimate before dispatch.
        estimate = len(json.dumps(messages, ensure_ascii=True)) // 3 + 1000
        output_limit = min(2200, remaining - estimate)
        if output_limit < 256:
            raise AIError("Research reached its token budget")
        budget["calls"] += 1
        reserved = estimate + output_limit
        budget["tokens"] += reserved
        if self.before_call is not None:
            await self.before_call(budget)
        if self.settings.groq_model.startswith("openai/gpt-oss-"):
            options.setdefault("reasoning_effort", "low")
        for attempt in range(3):
            try:
                result = await self.client.chat.completions.create(
                    model=self.settings.groq_model,
                    messages=messages,
                    max_completion_tokens=output_limit,
                    temperature=0.1,
                    **options,
                )
                usage = result.usage
                budget["tokens"] += (usage.total_tokens if usage else reserved) - reserved
                budget["input_tokens"] = budget.get("input_tokens", 0) + (
                    usage.prompt_tokens if usage else estimate
                )
                budget["output_tokens"] = budget.get("output_tokens", 0) + (
                    usage.completion_tokens if usage else output_limit
                )
                return result.choices[0].message.model_dump(exclude_none=True)
            except (groq.RateLimitError, groq.APIConnectionError, groq.InternalServerError) as exc:
                if attempt == 2:
                    raise AIError(
                        "Groq is temporarily unavailable or rate limited. Retry this job later."
                    ) from None
                retry = 0
                response = getattr(exc, "response", None)
                if response is not None:
                    try:
                        retry = float(response.headers.get("retry-after", "0"))
                    except ValueError:
                        pass
                if retry > 30:
                    raise AIError("Groq requested a longer cooldown. Please retry later.") from None
                await asyncio.sleep(max(retry, 2**attempt))
            except groq.APIStatusError as exc:
                if exc.status_code == 413:
                    raise AIError(
                        "Groq input exceeded the account limit. Reduce context or company coverage."
                    ) from None
                body = exc.body if isinstance(exc.body, dict) else {}
                code = (
                    body.get("error", body).get("code")
                    if isinstance(body.get("error", body), dict)
                    else None
                )
                if code in {"tool_use_failed", "json_validate_failed"} and attempt < 2:
                    messages = [
                        *messages,
                        {
                            "role": "user",
                            "content": "Return valid JSON matching the supplied schema, "
                            "or a single "
                            "valid supplied function call. Do not add other text.",
                        },
                    ]
                    await asyncio.sleep(1)
                    continue
                raise AIError(
                    "Groq rejected the request. Verify model access and configuration."
                ) from None
        raise AIError("Groq request failed")

    async def structured(self, schema: type[T], system: str, payload: dict, budget: dict) -> T:
        messages = [
            {
                "role": "system",
                "content": system + " Return only a JSON object matching the supplied schema.",
            },
            {
                "role": "user",
                "content": json.dumps({"input": payload, "schema": schema.model_json_schema()}),
            },
        ]
        # JSON object mode is compatible with tool-capable models; validation + one repair
        # is explicit.
        for attempt in range(2):
            message = await self.completion(
                messages, budget, response_format={"type": "json_object"}
            )
            try:
                return schema.model_validate_json(message.get("content") or "{}")
            except (ValidationError, ValueError):
                if attempt:
                    raise AIError(
                        "Model output failed schema validation after one correction"
                    ) from None
                messages += [
                    {"role": "assistant", "content": message.get("content") or "{}"},
                    {
                        "role": "user",
                        "content": (
                            "Output failed schema validation. Correct the JSON to the supplied"
                            " schema."
                        ),
                    },
                ]
        raise AIError("Invalid structured output")
