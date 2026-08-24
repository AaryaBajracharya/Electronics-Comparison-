import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


DATABASE_PATH = Path(__file__).parent / "database.db"
PRODUCTS_DIRECTORY = Path(__file__).parent / "products"

FILTER_FIELDS = {
    "id": {"column": "id", "type": "text"},
    "brand": {"column": "brand", "type": "text"},
    "price_npr": {"column": "price_npr", "type": "number"},
    "in_stock": {"column": "in_stock", "type": "boolean"},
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
    "graphics.type": {"json_path": "$.graphics.type", "type": "text"},
    "graphics.model": {"json_path": "$.graphics.model", "type": "text"},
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
    "memory.type": {"json_path": "$.memory.type", "type": "text"},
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
        "item_type": "text",
    },
    "ports.thunderbolt": {
        "json_path": "$.ports.thunderbolt",
        "type": "boolean",
    },
}

SUPPORTED_OPERATORS = {"eq", "neq", "gt", "gte", "lt", "lte", "contains", "in"}

_OPERATORS_BY_TYPE = {
    "text": {"eq", "neq", "contains", "in"},
    "number": {"eq", "neq", "gt", "gte", "lt", "lte", "in"},
    "boolean": {"eq", "neq", "in"},
    "array": {"contains"},
}

_SQL_OPERATORS = {
    "eq": "=",
    "neq": "!=",
    "gt": ">",
    "gte": ">=",
    "lt": "<",
    "lte": "<=",
}


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def create_database() -> None:
    with closing(get_connection()) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS laptops (
                id TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                model TEXT NOT NULL,
                price_npr INTEGER NOT NULL,
                in_stock INTEGER NOT NULL,
                document TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_laptops_price ON laptops(price_npr)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_laptops_brand ON laptops(brand)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_laptops_stock ON laptops(in_stock)"
        )


def _validate_product(product: Any, product_path: Path) -> dict[str, Any]:
    if not isinstance(product, dict):
        raise ValueError(f"Product must be a JSON object: {product_path}")

    required_fields = {"id", "brand", "model", "price_npr", "in_stock"}
    missing_fields = sorted(required_fields - product.keys())
    if missing_fields:
        fields = ", ".join(missing_fields)
        raise ValueError(f"Missing required fields in {product_path}: {fields}")

    if not isinstance(product["id"], str) or not product["id"]:
        raise ValueError(f"Product id must be a non-empty string: {product_path}")
    if product_path.stem != product["id"]:
        raise ValueError(
            f"Filename must match product id '{product['id']}': {product_path.name}"
        )
    for field in ("brand", "model"):
        if not isinstance(product[field], str) or not product[field]:
            raise ValueError(f"Product {field} must be a non-empty string: {product_path}")
    if (
        not isinstance(product["price_npr"], int)
        or isinstance(product["price_npr"], bool)
        or product["price_npr"] < 0
    ):
        raise ValueError(f"Product price_npr must be a non-negative integer: {product_path}")
    if not isinstance(product["in_stock"], bool):
        raise ValueError(f"Product in_stock must be a boolean: {product_path}")

    return product


def seed_database(products_directory: Path | str) -> None:
    products_path = Path(products_directory)
    if not products_path.is_dir():
        raise FileNotFoundError(f"Product directory does not exist: {products_path}")

    create_database()
    product_files = sorted(products_path.glob("*.json"))

    with closing(get_connection()) as connection, connection:
        for product_path in product_files:
            try:
                product = json.loads(product_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON in {product_path}: {error}") from error

            product = _validate_product(product, product_path)
            connection.execute(
                """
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
                    document = excluded.document
                """,
                (
                    product["id"],
                    product["brand"],
                    product["model"],
                    product["price_npr"],
                    int(product["in_stock"]),
                    json.dumps(product),
                ),
            )


def reset_database(products_directory: Path | str) -> None:
    with closing(get_connection()) as connection, connection:
        connection.execute("DROP TABLE IF EXISTS laptops")
    create_database()
    seed_database(products_directory)


def get_laptop_by_id(product_id: str) -> dict | None:
    if not isinstance(product_id, str):
        raise TypeError("product_id must be a string")

    with closing(get_connection()) as connection:
        row = connection.execute(
            "SELECT document FROM laptops WHERE id = ?", (product_id,)
        ).fetchone()
    return json.loads(row["document"]) if row else None


def get_laptops_by_ids(product_ids: list[str]) -> list[dict]:
    if not isinstance(product_ids, list) or any(
        not isinstance(product_id, str) for product_id in product_ids
    ):
        raise TypeError("product_ids must be a list of strings")
    if not product_ids:
        return []

    unique_ids = list(dict.fromkeys(product_ids))
    placeholders = ", ".join("?" for _ in unique_ids)
    with closing(get_connection()) as connection:
        rows = connection.execute(
            f"SELECT id, document FROM laptops WHERE id IN ({placeholders})",
            unique_ids,
        ).fetchall()

    products_by_id = {row["id"]: json.loads(row["document"]) for row in rows}
    return [
        products_by_id[product_id]
        for product_id in product_ids
        if product_id in products_by_id
    ]


def _matches_type(value: Any, field_type: str) -> bool:
    if field_type == "text":
        return isinstance(value, str)
    if field_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if field_type == "boolean":
        return isinstance(value, bool)
    return False


def _validate_filter(filter_item: dict) -> tuple[dict[str, Any], str, Any]:
    if not isinstance(filter_item, dict):
        raise ValueError("Each filter must be an object")

    field = filter_item.get("field")
    operator = filter_item.get("operator")
    if field not in FILTER_FIELDS:
        raise ValueError(f"Unsupported filter field: {field}")
    if operator not in SUPPORTED_OPERATORS:
        raise ValueError(f"Unsupported filter operator: {operator}")

    field_config = FILTER_FIELDS[field]
    field_type = field_config["type"]
    if operator not in _OPERATORS_BY_TYPE[field_type]:
        raise ValueError(f"Operator '{operator}' is not valid for field '{field}'")
    if "value" not in filter_item:
        raise ValueError(f"Filter value is required for field '{field}'")

    value = filter_item["value"]
    if operator == "in":
        if not isinstance(value, list) or not value:
            raise ValueError(
                f"Operator 'in' requires a non-empty list for field '{field}'"
            )
        if any(not _matches_type(item, field_type) for item in value):
            raise ValueError(f"Invalid list value for field '{field}'")
    elif field_type == "array":
        item_type = field_config.get("item_type", "text")
        if not _matches_type(value, item_type):
            raise ValueError(f"Invalid value type for field '{field}'")
    elif not _matches_type(value, field_type):
        raise ValueError(f"Invalid value type for field '{field}'")

    return field_config, operator, value


def _build_filter_clause(filter_item: dict) -> tuple[str, list[Any]]:
    field_config, operator, value = _validate_filter(filter_item)

    if field_config["type"] == "array":
        clause = (
            "EXISTS ("
            "SELECT 1 FROM json_each("
            f"laptops.document, '{field_config['json_path']}'"
            ") WHERE json_each.value = ?"
            ")"
        )
        return clause, [value]

    if "column" in field_config:
        expression = field_config["column"]
    else:
        expression = f"json_extract(document, '{field_config['json_path']}')"

    if operator == "contains":
        return f"instr({expression}, ?) > 0", [value]
    if operator == "in":
        placeholders = ", ".join("?" for _ in value)
        return f"{expression} IN ({placeholders})", list(value)
    return f"{expression} {_SQL_OPERATORS[operator]} ?", [value]


def search_laptops(
    filters: list[dict],
    *,
    in_stock_only: bool = True,
    limit: int = 100,
) -> list[dict]:
    if not isinstance(filters, list):
        raise TypeError("filters must be a list")
    if not isinstance(in_stock_only, bool):
        raise TypeError("in_stock_only must be a boolean")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
        raise ValueError("limit must be a non-negative integer")

    clauses = []
    parameters: list[Any] = []
    if in_stock_only:
        clauses.append("in_stock = ?")
        parameters.append(1)

    for filter_item in filters:
        clause, values = _build_filter_clause(filter_item)
        clauses.append(clause)
        parameters.extend(values)

    query = "SELECT document FROM laptops"
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id ASC LIMIT ?"
    parameters.append(limit)

    with closing(get_connection()) as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [json.loads(row["document"]) for row in rows]


def _main() -> None:
    parser = argparse.ArgumentParser(description="Initialize the laptop database")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Recreate the laptops table before seeding",
    )
    args = parser.parse_args()

    if args.reset:
        reset_database(PRODUCTS_DIRECTORY)
    else:
        create_database()
        seed_database(PRODUCTS_DIRECTORY)

    print(f"Database seeded from {PRODUCTS_DIRECTORY}")


if __name__ == "__main__":
    _main()
