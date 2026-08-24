from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator

from comparison_engine import search_and_rank
from language_processor import LanguageProcessorError, process_language


app = FastAPI(title="Laptop Recommendations API")


class RecommendationRequest(BaseModel):
    query: str

    @field_validator("query")
    @classmethod
    def validate_query(cls, query: str) -> str:
        query = query.strip()
        if not query:
            raise ValueError("Query must not be empty")
        return query


@app.post("/recommendations")
def recommend_laptops(request: RecommendationRequest) -> dict:
    try:
        parsed_query = process_language(request.query)
    except LanguageProcessorError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "products": search_and_rank(
            filters=parsed_query["filters"],
            limit=10,
        )
    }
