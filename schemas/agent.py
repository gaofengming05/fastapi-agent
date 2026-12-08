from datetime import datetime, timedelta, timezone
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SearchNewsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    keyword: str = Field(min_length=1, max_length=80)
    category_id: int | None = Field(None, ge=1)
    start_time: datetime | None = Field(None, description="开始时间，例如2026-11-20T00:00:00，默认北京时间；带时区会转换为北京时间")
    end_time: datetime | None = Field(None, description="结束时间，例如2026-11-20T23:59:59，默认北京时间；带时区会转换为北京时间")
    limit: int = Field(5, ge=1, le=5)

    @model_validator(mode="after")
    def check_dates(self):
        for name in ("start_time", "end_time"):
            value = getattr(self, name)
            if value and value.tzinfo:
                setattr(self, name, value.astimezone(timezone(timedelta(hours=8))).replace(tzinfo=None))
        if self.start_time and self.end_time and self.start_time > self.end_time:
            raise ValueError("开始时间不能晚于结束时间")
        return self


class ReadNewsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    news_id: int = Field(ge=1)


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    message: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None


class FinalAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=6000)
    source_ids: list[int] = Field(default_factory=list, max_length=10)
