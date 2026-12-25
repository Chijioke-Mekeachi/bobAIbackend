from pydantic import BaseModel, ConfigDict, Field, field_validator


class WebSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500, examples=["Latest developments in artificial intelligence"])
    max_results: int = Field(default=10, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("query must not be blank")
        return value

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "Latest developments in artificial intelligence",
                "max_results": 10,
            }
        }
    )


class WebSearchResult(BaseModel):
    title: str | None = None
    url: str
    domain: str | None = None
    snippet: str | None = None
    published_date: str | None = None
    citation_start: int | None = None
    citation_end: int | None = None


class WebSearchCitation(BaseModel):
    url: str
    title: str | None = None
    citation_start: int | None = None
    citation_end: int | None = None


class WebSearchMetadata(BaseModel):
    provider: str = "openai"
    search_enabled: bool = True
    results_count: int
    response_id: str | None = None
    model: str | None = None


class WebSearchResponse(BaseModel):
    success: bool = True
    query: str
    answer: str
    results: list[WebSearchResult]
    citations: list[WebSearchCitation]
    metadata: WebSearchMetadata
