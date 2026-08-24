import json
import os
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError
import requests

from database import FILTER_FIELDS


load_dotenv(Path(__file__).parent / ".env")

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

FilterValue = (
    str
    | int
    | float
    | bool
    | list[str]
    | list[int]
    | list[float]
    | list[bool]
)


class Filter(BaseModel):
    field: str
    operator: Literal["eq", "neq", "gt", "gte", "lt", "lte", "contains", "in"]
    value: FilterValue


class LanguageProcessorResult(BaseModel):
    filters: list[Filter]


class LanguageProcessorError(Exception):
    pass


allowed_fields = "\n".join(f"- {field}" for field in FILTER_FIELDS)

SYSTEM_PROMPT = f"""
You are the natural-language query parser for a laptop search engine.

Your only task is to convert a user's laptop search request into structured filters.

You DO NOT recommend laptops.
You DO NOT rank laptops.
You DO NOT search the database.
You DO NOT explain your reasoning.
You DO NOT generate SQL.
You DO NOT generate MongoDB queries.
You DO NOT answer the user's request conversationally.

Return only structured filter data matching the provided output schema.

Each filter has:

- field
- operator
- value

Only use fields from the provided ALLOWED FIELDS list.

Only use these operators:

- eq
- neq
- gt
- gte
- lt
- lte
- contains
- in

Never invent fields.
Never invent unsupported operators.
Only create a filter when the user actually imposes a requirement.
Do not turn general use cases into arbitrary hardware requirements.

For example, "gaming laptop" must NOT automatically become:

graphics.model = RTX 4060
memory.installed_gb >= 16
display.refresh_rate_hz >= 144

unless the user explicitly requests those specifications.

Do not invent numeric thresholds for vague descriptions. For example, "lightweight"
must not automatically become design.weight_kg <= 1.5 unless the application
explicitly defines such a mapping.

Similarly, these descriptions must not create arbitrary numeric filters:

- good battery
- fast
- good screen
- powerful
- portable

For the current prototype, omit vague qualities that cannot be represented safely
as exact filters.

Interpret explicit constraints literally.

Examples:

"under 190k"
-> price_npr <= 190000

"at least 16GB RAM"
-> memory.installed_gb >= 16

"32GB RAM"
-> memory.installed_gb >= 32

"must be black"
-> appearance.color_families contains "black"

"RTX 4060"
-> graphics.model = GeForce RTX 4060 Laptop GPU

"Ryzen 7"
-> processor.brand = AMD
-> processor.family = Ryzen
-> processor.tier = 7

"No HP"
-> brand != HP

Normalize common spelling and terminology.

Examples:

grey -> gray
190k -> 190000
180K -> 180000
1 lakh -> 100000
1.5 lakh -> 150000
2 lakh -> 200000

Unless another currency is explicitly provided, assume laptop prices are NPR.

For a price phrase such as "around 180k", represent it as an approximate range
using +/-10%:

price_npr >= 162000
price_npr <= 198000

For "under 180k", use price_npr <= 180000.
For "above 180k", use price_npr >= 180000.

For "between 170k and 190k", generate two filters:

price_npr >= 170000
price_npr <= 190000

Generic colors should use appearance.color_families rather than manufacturer
marketing color names. Do not treat gray as black.

Normalize known processor terminology.

"Ryzen 7" means:

processor.brand = AMD
processor.family = Ryzen
processor.tier = 7

"Ryzen 7 8845HS" should additionally filter:

processor.model = Ryzen 7 8845HS

"Core i7" means:

processor.brand = Intel
processor.family = Core
processor.tier = 7

"Core Ultra 7" is different from Core i7.

Normalize known GPU shorthand:

RTX 4050 -> GeForce RTX 4050 Laptop GPU
RTX 4060 -> GeForce RTX 4060 Laptop GPU
RTX 4070 -> GeForce RTX 4070 Laptop GPU

Do not invent GPU TGP, VRAM, performance, or other properties from a GPU model.

Missing user requirements should remain missing.
Do not make the query artificially restrictive.

The output should contain:

{{
    "filters": [...]
}}

ALLOWED FIELDS:

{allowed_fields}
"""


_OPERATORS_BY_TYPE = {
    "text": {"eq", "neq", "contains", "in"},
    "number": {"eq", "neq", "gt", "gte", "lt", "lte", "in"},
    "boolean": {"eq", "neq", "in"},
    "array": {"contains"},
}


def _matches_type(value: Any, field_type: str) -> bool:
    if field_type == "text":
        return isinstance(value, str)
    if field_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if field_type == "boolean":
        return isinstance(value, bool)
    return False


def _validate_filter(filter_item: Filter) -> None:
    if filter_item.field not in FILTER_FIELDS:
        raise LanguageProcessorError(f"Unsupported filter field: {filter_item.field}")

    field_config = FILTER_FIELDS[filter_item.field]
    field_type = field_config["type"]
    if filter_item.operator not in _OPERATORS_BY_TYPE[field_type]:
        raise LanguageProcessorError(
            f"Operator '{filter_item.operator}' is not valid for field "
            f"'{filter_item.field}'"
        )

    if filter_item.operator == "in":
        if not isinstance(filter_item.value, list) or not filter_item.value:
            raise LanguageProcessorError(
                f"Operator 'in' requires a non-empty list for field '{filter_item.field}'"
            )
        if any(not _matches_type(value, field_type) for value in filter_item.value):
            raise LanguageProcessorError(
                f"Invalid list value for field '{filter_item.field}'"
            )
        return

    expected_type = field_config.get("item_type", field_type)
    if not _matches_type(filter_item.value, expected_type):
        raise LanguageProcessorError(
            f"Invalid value type for field '{filter_item.field}'"
        )


def process_language(query: str) -> dict:
    if not isinstance(query, str) or not query.strip():
        raise LanguageProcessorError("Query must be a non-empty string")

    try:
        response_schema = LanguageProcessorResult.model_json_schema()
        response = requests.post(
            f"{OLLAMA_HOST}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            f"{SYSTEM_PROMPT}\n\nJSON SCHEMA:\n"
                            f"{json.dumps(response_schema)}"
                        ),
                    },
                    {"role": "user", "content": query},
                ],
                "format": response_schema,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=180,
        )
        if not response.ok:
            try:
                error_message = response.json().get("error", response.text)
            except ValueError:
                error_message = response.text
            raise LanguageProcessorError(
                f"Ollama request failed ({response.status_code}): {error_message}"
            )

        response_data = response.json()
        content = response_data.get("message", {}).get("content")
        if not content:
            raise LanguageProcessorError("Ollama returned an empty response")
        result = LanguageProcessorResult.model_validate_json(content)
    except LanguageProcessorError:
        raise
    except requests.RequestException as error:
        raise LanguageProcessorError(f"Could not connect to Ollama: {error}") from error
    except (ValidationError, ValueError, TypeError) as error:
        raise LanguageProcessorError(
            f"Ollama returned invalid structured output: {error}"
        ) from error
    except Exception as error:
        raise LanguageProcessorError(f"Ollama request failed: {error}") from error

    for filter_item in result.filters:
        _validate_filter(filter_item)

    return result.model_dump()
