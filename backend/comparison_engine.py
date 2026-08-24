import database


def rank_by_price(laptops: list[dict]) -> list[dict]:
    return sorted(laptops, key=lambda laptop: laptop["price_npr"])


def search_and_rank(filters: list[dict], limit: int = 10) -> list[dict]:
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
        raise ValueError("limit must be a non-negative integer")

    matching_laptops = database.search_laptops(filters)
    ranked_laptops = rank_by_price(matching_laptops)[:limit]

    return [
        {
            "product": laptop,
            "rank": rank,
            "price_npr": laptop["price_npr"],
        }
        for rank, laptop in enumerate(ranked_laptops, start=1)
    ]


def compare_laptops(product_ids: list[str]) -> list[dict]:
    return database.get_laptops_by_ids(product_ids)
