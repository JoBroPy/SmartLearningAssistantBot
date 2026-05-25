from pydantic import BaseModel, Field


class UserProfile(BaseModel):
    """
    Профиль пользователя, на основе которого строится образовательный маршрут.
    """

    user_id: int
    goal: str
    sphere: str
    level: str
    hours_per_week: int
    format_preference: str

class RoadmapRequest(BaseModel):
    user_id: int = Field(..., description="Telegram user ID")
    goal: str = Field(..., min_length=5, description="Цель обучения")
    sphere: str = Field(..., description="Сфера интересов")
    level: str = Field(..., description="Уровень подготовки")
    hours_per_week: int = Field(..., ge=1, le=80, description="Часов в неделю")
    format_preference: str = Field(..., description="Предпочтительный формат")

class RoadmapResponse(BaseModel):
    success: bool
    roadmap_id: str | None = None
    message: str
    error: str | None = None