from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from models.scheme import RoadmapRequest, RoadmapResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Education Roadmap API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*"  # ← Разрешить ВСЕ (только для разработки!)
    ],
    allow_credentials=True,
    allow_methods=["*"],  # GET, POST, PUT, DELETE и т.д.
    allow_headers=["*"],  # Разрешить все заголовки
)


@app.post("/api/v1/roadmap/generate/13228", response_model=RoadmapResponse)
async def generate_roadmap(request: RoadmapRequest) -> RoadmapResponse:
    """
    Генерирует персональный образовательный маршрут.

    Принимает данные пользователя, возвращает ID сгенерированного маршрута
    или ошибку валидации.
    """
    # Здесь будет логика генерации (вызов AI-сервиса, сохранение в БД и т.д.)
    # Для примера — заглушка:

    if request.level not in ["новичок", "есть база", "меняю сферу"]:
        raise HTTPException(status_code=400, detail="Неверный уровень")

    # Имитация генерации
    roadmap_id = f"rm_{request.user_id}_{request.sphere[:3]}"

    return RoadmapResponse(
        success=True,
        roadmap_id=roadmap_id,
        message="Маршрут успешно сгенерирован",
        error=None,
    )
#
#
# @app.get("/health")
# async def health_check() -> dict[str, str]:
#     """Эндпоинт для проверки работоспособности."""
#     return {"status": "ok", "service": "education-roadmap-api"}