import json
import logging
from typing import Any

from aiogram import F, Router
from aiogram.types import CallbackQuery
from redis.asyncio import Redis

from models.scheme import UserProfile
from services.ai_service import AIRoadmapService
from services.roadmap_builder import RoadmapBuilder
from utils.formatters import escape_markdown


router = Router(name="roadmap")
logger = logging.getLogger(__name__)

ai_service = AIRoadmapService()


async def save_roadmap_to_redis(redis: Redis, user_id: int, roadmap: dict[str, Any]) -> None:
    """
    Сохраняет сгенерированный маршрут в Redis.
    """
    key = f"user:{user_id}:roadmap"
    await redis.set(key, json.dumps(roadmap, ensure_ascii=False))


async def get_roadmap_from_redis(redis: Redis, user_id: int) -> dict[str, Any] | None:
    """
    Получает маршрут пользователя из Redis.
    """
    key = f"user:{user_id}:roadmap"
    raw_data = await redis.get(key)

    if not raw_data:
        return None

    try:
        return json.loads(raw_data)
    except json.JSONDecodeError:
        return None


async def save_feedback_to_redis(
    redis: Redis,
    user_id: int,
    step_number: int,
    feedback: str,
) -> None:
    """
    Сохраняет фидбек пользователя по конкретному шагу.
    """
    key = f"user:{user_id}:feedback"
    feedback_item = {
        "step_number": step_number,
        "feedback": feedback,
    }
    await redis.rpush(key, json.dumps(feedback_item, ensure_ascii=False))


async def send_generated_roadmap(
    bot,
    chat_id: int,
    redis: Redis,
    profile: UserProfile,
) -> None:
    """
    Генерирует маршрут, валидирует его и отправляет пользователю.
    Каждый шаг отправляется отдельным сообщением.
    """
    try:
        raw_json = await ai_service.generate_roadmap(profile)
        roadmap = RoadmapBuilder.parse_and_validate(raw_json)

        await save_roadmap_to_redis(redis=redis, user_id=profile.user_id, roadmap=roadmap)

        summary = escape_markdown(roadmap["summary"])

        await bot.send_message(
            chat_id=chat_id,
            text=f"🧑‍🎓 *Твой профиль*\n\n{summary}",
        )

        for step in roadmap["steps"]:
            text = RoadmapBuilder.format_step_message(step)
            keyboard = RoadmapBuilder.step_feedback_keyboard(step["number"])

            await bot.send_message(
                chat_id=chat_id,
                text=text,
                reply_markup=keyboard,
                disable_web_page_preview=True,
            )

    except Exception as error:
        logger.exception("Ошибка генерации маршрута: %s", error)

        await bot.send_message(
            chat_id=chat_id,
            text=(
                "⚠️ Не получилось сгенерировать маршрут\\.\n\n"
                "Проверь API\\-ключ и попробуй ещё раз через /start\\."
            ),
        )


@router.callback_query(F.data.startswith("feedback:"))
async def process_step_feedback(
    callback: CallbackQuery,
    redis: Redis,
) -> None:
    """
    Обрабатывает фидбек по шагу и при необходимости генерирует заменяющий шаг.
    Формат callback_data: feedback:<step_number>:<feedback_type>
    """
    await callback.answer("Фидбек сохранён")


    try:
        _, step_number_raw, feedback_type = callback.data.split(":", maxsplit=2)
        step_number = int(step_number_raw)

        await save_feedback_to_redis(
            redis=redis,
            user_id=callback.from_user.id,
            step_number=step_number,
            feedback=feedback_type,
        )

        if feedback_type == "done":
            await callback.message.answer("🎉 Отлично\\! Шаг отмечен как пройденный\\.")
            return

        roadmap = await get_roadmap_from_redis(redis=redis, user_id=callback.from_user.id)

        if not roadmap:
            await callback.message.answer(
                "⚠️ Я не нашёл текущий маршрут\\. Запусти /start, чтобы создать новый\\."
            )
            return

        current_step = next(
            (step for step in roadmap["steps"] if int(step["number"]) == step_number),
            None,
        )

        if not current_step:
            await callback.message.answer("⚠️ Не удалось найти этот шаг маршрута\\.")
            return

        await callback.message.answer(
            "🔁 Подбираю заменяющий шаг с учётом твоего фидбека\\."
        )

        replacement_raw_json = await ai_service.generate_replacement_step(
            current_step=current_step,
            feedback=feedback_type,
        )

        replacement_step = RoadmapBuilder.parse_and_validate_step(replacement_raw_json)
        replacement_step["number"] = step_number

        # Обновляем шаг в сохранённом маршруте
        updated_steps = []
        for step in roadmap["steps"]:
            if int(step["number"]) == step_number:
                updated_steps.append(replacement_step)
            else:
                updated_steps.append(step)

        roadmap["steps"] = updated_steps

        await save_roadmap_to_redis(
            redis=redis,
            user_id=callback.from_user.id,
            roadmap=roadmap,
        )

        await callback.message.answer(
            text=RoadmapBuilder.format_step_message(replacement_step),
            reply_markup=RoadmapBuilder.step_feedback_keyboard(step_number),
            disable_web_page_preview=True,
        )

    except Exception as error:
        logger.exception("Ошибка обработки фидбека: %s", error)

        await callback.message.answer(
            "⚠️ Не получилось обработать фидбек\\. Попробуй ещё раз позже\\."
        )