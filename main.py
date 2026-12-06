
import asyncio
import dataclasses
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from spotapi import Public


app = FastAPI(
    title="Spotify Search API",
    description=(
        "Unofficial Spotify public catalogue search API. "
        "Returns full SpotAPI search data."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Convert SpotAPI objects into complete JSON data
# --------------------------------------------------

def serialize(value: Any):
    if value is None:
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    if isinstance(value, (list, tuple, set)):
        return [serialize(item) for item in value]

    if isinstance(value, dict):
        return {
            str(key): serialize(item)
            for key, item in value.items()
        }

    if dataclasses.is_dataclass(value):
        return serialize(dataclasses.asdict(value))

    if hasattr(value, "model_dump"):
        try:
            return serialize(value.model_dump(mode="json"))
        except TypeError:
            return serialize(value.model_dump())

    if hasattr(value, "dict"):
        try:
            return serialize(value.dict())
        except Exception:
            pass

    if hasattr(value, "__dict__"):
        return {
            str(key): serialize(item)
            for key, item in vars(value).items()
            if not key.startswith("_")
        }

    if hasattr(value, "__slots__"):
        output = {}

        for key in value.__slots__:
            if key.startswith("_"):
                continue

            try:
                output[key] = serialize(getattr(value, key))
            except Exception:
                continue

        if output:
            return output

    return str(value)


# --------------------------------------------------
# Root endpoint
# --------------------------------------------------

@app.get("/")
async def home():
    return {
        "name": "Spotify Search API",
        "status": "online",
        "version": "1.0.0",
        "documentation": "/docs",
        "search_endpoint": "/search",
        "supported_types": [
            "track",
            "playlist",
            "album",
            "artist",
        ],
        "maximum_results": 100,
        "example": "/search?query=Daft%20Punk&type=track&limit=50",
    }


# --------------------------------------------------
# Health endpoint
# --------------------------------------------------

@app.get("/health")
async def health():
    return {
        "status": "healthy"
    }


# --------------------------------------------------
# Spotify search endpoint
# --------------------------------------------------

@app.get("/search")
async def search_spotify(
    query: str = Query(
        ...,
        min_length=1,
        max_length=200,
        description="Spotify search query",
    ),
    search_type: str = Query(
        default="track",
        alias="type",
        description="track, playlist, album, or artist",
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
        description="Number of results to request",
    ),
):
    query = query.strip()
    search_type = search_type.strip().lower()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty.",
        )

    allowed_types = {
        "track",
        "playlist",
        "album",
        "artist",
    }

    if search_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid search type",
                "supported_types": sorted(allowed_types),
            },
        )

    try:
        # Search Spotify's public catalogue.
        result = await Public.search(
            query,
            types=search_type,
            limit=limit,
        )

        # Serialize the entire search response.
        full_data = serialize(result)

        # Get the selected category's results.
        category_name = search_type + "s"

        if search_type == "artist":
            category_name = "artists"

        category_results = getattr(
            result,
            category_name,
            [],
        )

        category_results = serialize(category_results)

        if not isinstance(category_results, list):
            category_results = []

        return {
            "success": True,
            "query": query,
            "type": search_type,
            "limit": limit,
            "returned": len(category_results),

            # All result objects for the selected category.
            "results": category_results,

            # Full serialized SpotAPI search response.
            "data": full_data,
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail={
                "error": "Spotify search failed",
                "message": str(error),
            },
        )


# --------------------------------------------------
# Run locally
# Render starts this app using its configured command.
# --------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
