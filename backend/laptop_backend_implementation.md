# Backend Implementation Instructions

Create a small Python backend for a laptop search and comparison system.

The backend should contain three application files:

```text
language_processor.py
comparison_engine.py
database.py
```

It should also use:

```text
database.db
.env
.env.example
.gitignore
products/
```

Recommended structure:

```text
backend/
├── language_processor.py
├── comparison_engine.py
├── database.py
├── database.db
├── .env
├── .env.example
├── .gitignore
│
└── products/
    ├── lenovo-loq-15-r7-4050-16-512.json
    ├── asus-tuf-a15-r7-4060-16-1tb.json
    └── ...
```

The architecture should be:

```text
User natural-language query
        ↓
language_processor.py
        ↓
{
    "filters": [...]
}
        ↓
comparison_engine.py
        ↓
database.py
        ↓
database.db
        ↓
matching laptops
        ↓
price-based ranking
```

Keep the first version intentionally simple.

Do not add:

```text
vector databases
embeddings
MongoDB
ORMs
machine-learning ranking
microservices
AI-generated SQL
```

---

# 1. `database.py`

This file owns all SQLite interaction.

Other modules should not open SQLite connections or contain raw SQL unless absolutely necessary.

Use Python's built-in:

```python
import sqlite3
```

No ORM is required.

## Database File

Use:

```text
database.db
```

Resolve the database path relative to `database.py`, not the current working directory.

Example:

```python
from pathlib import Path

DATABASE_PATH = Path(__file__).parent / "database.db"
```

## Database Schema

Create one primary table:

```sql
CREATE TABLE IF NOT EXISTS laptops (
    id TEXT PRIMARY KEY,
    brand TEXT NOT NULL,
    model TEXT NOT NULL,
    price_npr INTEGER NOT NULL,
    in_stock INTEGER NOT NULL,
    document TEXT NOT NULL
);
```

The full laptop object is stored in `document` as JSON.

Commonly used fields are duplicated into normal SQLite columns:

```text
id
brand
model
price_npr
in_stock
```

Everything else remains inside the JSON document.

Do not create dozens of SQL columns for every possible laptop specification.

## Example Stored Product

Normal columns:

```text
id          lenovo-loq-15-r7-4050-16-512
brand       Lenovo
model       LOQ 15
price_npr   181999
in_stock    1
```

`document`:

```json
{
  "id": "lenovo-loq-15-r7-4050-16-512",
  "brand": "Lenovo",
  "model": "LOQ 15",
  "price_npr": 181999,
  "in_stock": true,
  "appearance": {
    "manufacturer_color": "Luna Grey",
    "color_families": ["gray"]
  },
  "processor": {
    "brand": "AMD",
    "family": "Ryzen",
    "tier": 7,
    "model": "Ryzen 7 8845HS"
  },
  "graphics": {
    "type": "dedicated",
    "brand": "NVIDIA",
    "model": "GeForce RTX 4050 Laptop GPU",
    "vram_gb": 6,
    "tgp_w": 95
  },
  "memory": {
    "installed_gb": 16
  }
}
```

## `get_connection()`

Implement:

```python
def get_connection() -> sqlite3.Connection:
    ...
```

Responsibilities:

- connect to `database.db`
- set `row_factory = sqlite3.Row`
- return the connection

Do not maintain an unnecessary global connection.

## `create_database()`

Implement:

```python
def create_database() -> None:
    ...
```

Responsibilities:

- create `database.db` if needed
- create the `laptops` table
- create useful indexes

Create at least:

```sql
CREATE INDEX IF NOT EXISTS idx_laptops_price
ON laptops(price_npr);

CREATE INDEX IF NOT EXISTS idx_laptops_brand
ON laptops(brand);

CREATE INDEX IF NOT EXISTS idx_laptops_stock
ON laptops(in_stock);
```

## `seed_database()`

Implement:

```python
def seed_database(products_directory: Path | str) -> None:
    ...
```

Read every `*.json` inside the product directory.

Each JSON file contains exactly one laptop object.

For every file:

1. Parse the JSON.
2. Verify the top-level value is an object.
3. Verify required fields exist.
4. Verify the filename matches the product ID.
5. Insert the record into SQLite.

Required fields:

```text
id
brand
model
price_npr
in_stock
```

Example:

```text
products/lenovo-loq-15.json
```

must contain:

```json
{
  "id": "lenovo-loq-15"
}
```

Use an upsert so reseeding is safe:

```sql
INSERT INTO laptops (
    id,
    brand,
    model,
    price_npr,
    in_stock,
    document
)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    brand = excluded.brand,
    model = excluded.model,
    price_npr = excluded.price_npr,
    in_stock = excluded.in_stock,
    document = excluded.document;
```

Serialize the complete product using:

```python
json.dumps(product)
```

## `reset_database()`

Provide:

```python
def reset_database(products_directory: Path | str) -> None:
    ...
```

This is for development only.

It should:

1. remove or recreate the current laptop table/database
2. recreate the schema
3. reseed all product JSON files

## `get_laptop_by_id()`

Implement:

```python
def get_laptop_by_id(product_id: str) -> dict | None:
    ...
```

Return the parsed JSON document, not the raw SQLite row.

## `get_laptops_by_ids()`

Implement:

```python
def get_laptops_by_ids(product_ids: list[str]) -> list[dict]:
    ...
```

Preserve the order supplied by the caller.

## `search_laptops()`

Implement:

```python
def search_laptops(
    filters: list[dict],
    *,
    in_stock_only: bool = True,
    limit: int = 100,
) -> list[dict]:
    ...
```

This function receives already validated filter objects.

It should:

1. validate each field against `FILTER_FIELDS`
2. validate each operator
3. build parameterized SQL
4. execute the query
5. parse each `document`
6. return a list of laptop dictionaries

---

# Filter Registry

Do not let the LLM use arbitrary field paths.

Define a single canonical field registry in `database.py`.

Example:

```python
FILTER_FIELDS = {
    "id": {
        "column": "id",
        "type": "text",
    },
    "brand": {
        "column": "brand",
        "type": "text",
    },
    "price_npr": {
        "column": "price_npr",
        "type": "number",
    },
    "in_stock": {
        "column": "in_stock",
        "type": "boolean",
    },
    "processor.brand": {
        "json_path": "$.processor.brand",
        "type": "text",
    },
    "processor.family": {
        "json_path": "$.processor.family",
        "type": "text",
    },
    "processor.tier": {
        "json_path": "$.processor.tier",
        "type": "number",
    },
    "processor.model": {
        "json_path": "$.processor.model",
        "type": "text",
    },
    "graphics.type": {
        "json_path": "$.graphics.type",
        "type": "text",
    },
    "graphics.model": {
        "json_path": "$.graphics.model",
        "type": "text",
    },
    "graphics.vram_gb": {
        "json_path": "$.graphics.vram_gb",
        "type": "number",
    },
    "graphics.tgp_w": {
        "json_path": "$.graphics.tgp_w",
        "type": "number",
    },
    "memory.installed_gb": {
        "json_path": "$.memory.installed_gb",
        "type": "number",
    },
    "memory.type": {
        "json_path": "$.memory.type",
        "type": "text",
    },
    "memory.upgradeable": {
        "json_path": "$.memory.upgradeable",
        "type": "boolean",
    },
    "storage.total_gb": {
        "json_path": "$.storage.total_gb",
        "type": "number",
    },
    "display.size_inches": {
        "json_path": "$.display.size_inches",
        "type": "number",
    },
    "display.panel_type": {
        "json_path": "$.display.panel_type",
        "type": "text",
    },
    "display.refresh_rate_hz": {
        "json_path": "$.display.refresh_rate_hz",
        "type": "number",
    },
    "display.brightness_nits": {
        "json_path": "$.display.brightness_nits",
        "type": "number",
    },
    "display.srgb_percent": {
        "json_path": "$.display.srgb_percent",
        "type": "number",
    },
    "design.weight_kg": {
        "json_path": "$.design.weight_kg",
        "type": "number",
    },
    "battery.capacity_wh": {
        "json_path": "$.battery.capacity_wh",
        "type": "number",
    },
    "battery.measured_runtime_minutes": {
        "json_path": "$.battery.measured_runtime_minutes",
        "type": "number",
    },
    "appearance.color_families": {
        "json_path": "$.appearance.color_families",
        "type": "array",
    },
    "ports.thunderbolt": {
        "json_path": "$.ports.thunderbolt",
        "type": "boolean",
    },
}
```

Add more fields later as the product schema grows.

---

# Supported Operators

Initially support only:

```text
eq
neq
gt
gte
lt
lte
contains
in
```

Do not let the LLM invent operators.

Example:

```python
{
    "field": "price_npr",
    "operator": "lte",
    "value": 190000,
}
```

Example:

```python
{
    "field": "appearance.color_families",
    "operator": "contains",
    "value": "black",
}
```

---

# SQLite JSON Queries

For scalar JSON fields, use:

```sql
json_extract(document, '$.processor.tier') = ?
```

For arrays such as color families, use `json_each()`:

```sql
EXISTS (
    SELECT 1
    FROM json_each(
        laptops.document,
        '$.appearance.color_families'
    )
    WHERE json_each.value = ?
)
```

All user/LLM values must be SQL parameters.

Never interpolate values directly into SQL strings.

---

# Missing Fields

Missing values are valid.

Do not treat missing fields as zero.

For example, missing:

```text
graphics.tgp_w
```

means unknown TGP, not 0W.

A filter such as:

```text
graphics.tgp_w >= 90
```

should not match a product where TGP is missing.

---

# `database.py` CLI

Allow:

```bash
python database.py
```

to:

1. create `database.db`
2. create the schema
3. seed from `products/`

Also support:

```bash
python database.py --reset
```

to recreate and reseed the database.

Keep the CLI minimal.

---

# 2. `language_processor.py`

This module converts natural-language laptop search requests into structured filters.

It should use Gemini.

It must not:

```text
query SQLite
search products
rank products
generate SQL
return actual laptops
```

Its job is only:

```text
natural language
    ↓
Gemini
    ↓
validated filters
```

---

# Gemini Dependencies

Install:

```bash
pip install google-genai python-dotenv pydantic
```

Use:

```python
from google import genai
from google.genai import types
```

Do not use the deprecated older Gemini SDK.

---

# `.env`

Use:

```text
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.7-flash
```

Load it with:

```python
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.7-flash",
)

client = genai.Client()
```

`genai.Client()` should obtain the API key from the environment.

Never hard-code the key.

---

# `.env.example`

Create:

```text
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.7-flash
```

Do not put a real key in `.env.example`.

---

# `.gitignore`

Include:

```text
.env
database.db
__pycache__/
*.pyc
```

---

# Public Function

Implement:

```python
def process_language(query: str) -> dict:
    ...
```

Example:

```python
result = process_language(
    "Find me a black Ryzen 7 laptop under 190k"
)
```

Public output:

```python
{
    "filters": [
        ...
    ]
}
```

Do not return prose.

Do not return explanations.

Do not return rankings.

---

# Filter Structure

Each filter should contain:

```python
{
    "field": str,
    "operator": str,
    "value": object,
}
```

Example:

```python
{
    "filters": [
        {
            "field": "processor.brand",
            "operator": "eq",
            "value": "AMD",
        },
        {
            "field": "processor.family",
            "operator": "eq",
            "value": "Ryzen",
        },
        {
            "field": "processor.tier",
            "operator": "eq",
            "value": 7,
        },
        {
            "field": "appearance.color_families",
            "operator": "contains",
            "value": "black",
        },
        {
            "field": "price_npr",
            "operator": "lte",
            "value": 190000,
        },
    ]
}
```

---

# Structured Output

Use Pydantic.

Example:

```python
from typing import Any, Literal
from pydantic import BaseModel


class Filter(BaseModel):
    field: str
    operator: Literal[
        "eq",
        "neq",
        "gt",
        "gte",
        "lt",
        "lte",
        "contains",
        "in",
    ]
    value: Any


class LanguageProcessorResult(BaseModel):
    filters: list[Filter]
```

Use Gemini structured output.

Conceptually:

```python
response = client.models.generate_content(
    model=GEMINI_MODEL,
    contents=query,
    config=types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=LanguageProcessorResult,
        temperature=0,
    ),
)
```

Parse:

```python
result = LanguageProcessorResult.model_validate_json(
    response.text
)
```

Return:

```python
return result.model_dump()
```

If the installed `google-genai` version exposes the structured-output API slightly differently, use the current SDK-supported equivalent.

---

# Import Allowed Fields

`language_processor.py` may import:

```python
from database import FILTER_FIELDS
```

This is allowed because it only imports the schema/allowlist.

It must not open the database.

Build the allowed-field section dynamically:

```python
allowed_fields = "\n".join(
    f"- {field}"
    for field in FILTER_FIELDS
)
```

---

# Gemini System Prompt

Create a dedicated `SYSTEM_PROMPT` inside `language_processor.py`.

Build it dynamically using the current allowed fields.

Use the following system prompt content:

```text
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

For example:

"gaming laptop"

must NOT automatically become:

graphics.model = RTX 4060
memory.installed_gb >= 16
display.refresh_rate_hz >= 144

unless the user explicitly requests those specifications.

Do not invent numeric thresholds for vague descriptions.

For example:

"lightweight"

must not automatically become:

design.weight_kg <= 1.5

unless the application explicitly defines such a mapping.

Similarly:

"good battery"
"fast"
"good screen"
"powerful"
"portable"

must not create arbitrary numeric filters.

For the current prototype, omit vague qualities that cannot be represented safely as exact filters.

Interpret explicit constraints literally.

Examples:

"under 190k"
→ price_npr <= 190000

"at least 16GB RAM"
→ memory.installed_gb >= 16

"32GB RAM"
→ memory.installed_gb >= 32

"must be black"
→ appearance.color_families contains "black"

"RTX 4060"
→ graphics.model = canonical RTX 4060 laptop GPU name

"Ryzen 7"
→ processor.brand = AMD
→ processor.family = Ryzen
→ processor.tier = 7

"No HP"
→ brand != HP

Normalize common spelling and terminology.

Examples:

grey → gray

190k → 190000
180K → 180000
1 lakh → 100000
1.5 lakh → 150000
2 lakh → 200000

Unless another currency is explicitly provided, assume laptop prices are NPR.

For a price phrase such as:

"around 180k"

represent it as an approximate range using ±10%.

Example:

price_npr >= 162000
price_npr <= 198000

For:

"under 180k"

use:

price_npr <= 180000

For:

"above 180k"

use:

price_npr >= 180000

For:

"between 170k and 190k"

generate two filters:

price_npr >= 170000
price_npr <= 190000

Generic colors should use:

appearance.color_families

rather than manufacturer marketing color names.

Do not treat gray as black.

Normalize known processor terminology.

"Ryzen 7"

means:

processor.brand = AMD
processor.family = Ryzen
processor.tier = 7

"Ryzen 7 8845HS"

should additionally filter:

processor.model = Ryzen 7 8845HS

"Core i7"

means:

processor.brand = Intel
processor.family = Core
processor.tier = 7

"Core Ultra 7"

is different from Core i7.

Normalize known GPU shorthand.

For example:

RTX 4050
→ GeForce RTX 4050 Laptop GPU

RTX 4060
→ GeForce RTX 4060 Laptop GPU

RTX 4070
→ GeForce RTX 4070 Laptop GPU

Do not invent GPU TGP, VRAM, performance, or other properties from a GPU model.

Missing user requirements should remain missing.

Do not make the query artificially restrictive.

The output should contain:

{
    "filters": [...]
}

ALLOWED FIELDS:

{allowed_fields}
```

Build the final Python string dynamically:

```python
SYSTEM_PROMPT = f"""
...
ALLOWED FIELDS:

{allowed_fields}
"""
```

---

# Price Interpretation

Support Nepal-style prices.

Examples:

```text
190k       -> 190000
180K       -> 180000
2 lakh     -> 200000
1.75 lakh  -> 175000
```

Input:

```text
under 190k
```

becomes:

```python
{
    "field": "price_npr",
    "operator": "lte",
    "value": 190000,
}
```

Input:

```text
around 180k
```

becomes approximately:

```python
{
    "field": "price_npr",
    "operator": "gte",
    "value": 162000,
}
```

and:

```python
{
    "field": "price_npr",
    "operator": "lte",
    "value": 198000,
}
```

Use ±10% for the current prototype.

---

# Example Inputs

Input:

```text
Find me a black Ryzen 7 under 190k.
```

Expected:

```python
{
    "filters": [
        {
            "field": "processor.brand",
            "operator": "eq",
            "value": "AMD",
        },
        {
            "field": "processor.family",
            "operator": "eq",
            "value": "Ryzen",
        },
        {
            "field": "processor.tier",
            "operator": "eq",
            "value": 7,
        },
        {
            "field": "appearance.color_families",
            "operator": "contains",
            "value": "black",
        },
        {
            "field": "price_npr",
            "operator": "lte",
            "value": 190000,
        },
    ]
}
```

Input:

```text
RTX 4060, minimum 16GB RAM, no HP.
```

Expected:

```python
{
    "filters": [
        {
            "field": "graphics.model",
            "operator": "eq",
            "value": "GeForce RTX 4060 Laptop GPU",
        },
        {
            "field": "memory.installed_gb",
            "operator": "gte",
            "value": 16,
        },
        {
            "field": "brand",
            "operator": "neq",
            "value": "HP",
        },
    ]
}
```

Input:

```text
Something good for university.
```

Expected for this version:

```python
{
    "filters": []
}
```

Do not invent:

```text
weight <= 1.5kg
battery >= 8 hours
RAM >= 16GB
```

---

# Additional Validation

Do not trust Gemini output just because it matches the Pydantic structure.

After parsing, validate:

```python
filter_item.field in FILTER_FIELDS
```

Example:

```python
for filter_item in result.filters:
    if filter_item.field not in FILTER_FIELDS:
        raise ValueError(
            f"Unsupported filter field: {filter_item.field}"
        )
```

Also validate the value type using:

```python
FILTER_FIELDS[field]["type"]
```

where practical.

Never pass unchecked Gemini output to the SQL builder.

---

# Error Handling

Define:

```python
class LanguageProcessorError(Exception):
    pass
```

Raise it when:

- `GEMINI_API_KEY` is missing
- the Gemini request fails
- Gemini returns invalid structured output
- Gemini returns an unsupported field
- Gemini returns an unsupported operator
- the response cannot be parsed

Do not silently create fallback filters.

---

# 3. `comparison_engine.py`

This module connects the language processor output to the product database.

It should not:

```text
call Gemini
parse natural language
contain raw SQL
initialize the database
```

Its responsibilities are:

```text
1. accept filters
2. fetch matching products
3. remove products that fail hard requirements
4. rank remaining products
5. return ranked results
```

---

# Main Function

Implement:

```python
def search_and_rank(
    filters: list[dict],
    limit: int = 10,
) -> list[dict]:
    ...
```

Flow:

```text
filters
    ↓
database.search_laptops()
    ↓
matching laptops
    ↓
rank by price
    ↓
top results
```

---

# Filtering

Hard filtering happens before ranking.

Example:

```text
Required:
RTX 4060
16GB RAM
price <= 190000
```

A laptop costing `195000` should be excluded entirely, not merely ranked lower.

Likewise, 8GB RAM should not satisfy:

```text
memory.installed_gb >= 16
```

The database performs the actual filter execution.

The comparison engine orchestrates the search.

---

# Initial Ranking Strategy

Keep version 1 deliberately simple:

```text
lower price = better rank
```

Sort surviving products by:

```python
price_npr
```

ascending.

Example:

```python
def rank_by_price(laptops: list[dict]) -> list[dict]:
    return sorted(
        laptops,
        key=lambda laptop: laptop["price_npr"],
    )
```

Do not build a complex scoring model yet.

---

# Ranking Result Shape

Prefer returning a wrapper:

```python
{
    "product": {...},
    "rank": 1,
    "price_npr": 174999,
}
```

Example:

```python
[
    {
        "product": {...},
        "rank": 1,
        "price_npr": 174999,
    },
    {
        "product": {...},
        "rank": 2,
        "price_npr": 181500,
    },
]
```

Do not mutate the stored product object permanently.

---

# Exact Laptop Comparison

Also implement:

```python
def compare_laptops(product_ids: list[str]) -> list[dict]:
    ...
```

This is for direct comparisons where the application already knows the IDs.

Fetch products using:

```python
database.get_laptops_by_ids()
```

Do not apply search filters.

Preserve requested order.

Version 1 can simply return the full product documents.

Later this can be expanded to calculate:

```text
difference rows
field winners
performance scores
use-case scores
trade-offs
```

Do not build those yet unless required.

---

# Application Flow

Example:

```python
from language_processor import process_language
from comparison_engine import search_and_rank


query = "Find me a black Ryzen 7 laptop under 190k"

parsed = process_language(query)

results = search_and_rank(
    filters=parsed["filters"]
)
```

Conceptually:

```text
"Find me a black Ryzen 7 under 190k"
                    │
                    ▼
         language_processor.py
                    │
                    ▼
{
    "filters": [
        Ryzen,
        tier 7,
        black,
        price <= 190000
    ]
}
                    │
                    ▼
         comparison_engine.py
                    │
                    ▼
              database.py
                    │
                    ▼
              database.db
                    │
                    ▼
            matching laptops
                    │
                    ▼
          sort by lowest price
```

---

# Responsibility Boundaries

## `language_processor.py`

Responsible for:

```text
natural-language parsing
term normalization
price interpretation
hard filter generation
Gemini integration
structured-output validation
```

Not responsible for:

```text
SQLite
product retrieval
ranking
recommendations
```

## `comparison_engine.py`

Responsible for:

```text
search orchestration
price ranking
exact comparison by product IDs
future scoring logic
```

Not responsible for:

```text
natural-language parsing
Gemini
SQL
database creation
```

## `database.py`

Responsible for:

```text
database.db
SQLite schema
product seeding
safe filter execution
JSON queries
product retrieval
filter-field registry
```

Not responsible for:

```text
AI
natural-language interpretation
recommendation logic
ranking
```

---

# Development Workflow

Initial setup:

```bash
python database.py
```

This should:

```text
create database.db
create the laptops table
seed products/*.json
```

If product JSON files change:

```bash
python database.py --reset
```

to recreate/reseed the development database.

The JSON files remain the canonical synthetic seed data for now.

`database.db` is a generated local development artifact.

---

# Final Scope

Version 1 should accomplish:

```text
natural language
    ↓
Gemini
    ↓
filters
    ↓
SQLite filtering
    ↓
price ranking
```

Prioritize:

```text
correct structured filters
safe SQL
simple SQLite storage
sparse JSON product documents
correct handling of missing fields
easy reseeding
predictable ranking
```

Do not over-engineer beyond this initial flow.
