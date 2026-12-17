from pydantic import BaseModel, Field


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=80, max_length=20_000, description="The text to summarise")
    max_sentences: int = Field(default=3, ge=1, le=8, description="How many sentences the summary may use")


class SummarizeResponse(BaseModel):
    summary: str
    method: str
    sentences: int
    compression: float
    characters_in: int
    characters_out: int
