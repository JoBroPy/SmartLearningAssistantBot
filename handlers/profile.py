import json

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from redis.asyncio import Redis

from handlers.roadmap import send_generated_roadmap
from keyboards.inline import format_keyboard, level_keyboard, sphere_keyboard
from models.scheme import UserProfile
from states.profile_states import ProfileStates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert
from models.database import Users


router = Router(name="profile")


async def save_profile_to_redis(redis: Redis, profile: UserProfile) -> None:
    """
    Сохраняет профиль пользователя в Redis.
    """
    key = f"user:{profile.user_id}:profile"
    await redis.set(key, json.dumps(profile.model_dump(), ensure_ascii=False))


@router.message(ProfileStates.waiting_for_goal)
async def process_goal(message: Message, state: FSMContext) -> None:
    """
    Сохраняет цель обучения и спрашивает сферу.
    """
    goal = message.text.strip() if message.text else ""

    if len(goal) < 5:
        await message.answer(
            "Пожалуйста, опиши цель чуть подробнее\\. "
            "Например: `хочу стать frontend\\-разработчиком`\\."
        )
        return

    await state.update_data(goal=goal)
    await state.set_state(ProfileStates.waiting_for_sphere)

    await message.answer(
        "🧭 *Вопрос 2/5*\n\n"
        "Какая сфера тебе интересна?",
        reply_markup=sphere_keyboard(),
    )

@router.callback_query(ProfileStates.waiting_for_sphere, F.data.startswith("sphere:"))
async def process_sphere(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()

    sphere = callback.data.split(":", maxsplit=1)[1]

    # Если выбрали "Другое" — просим ввести вручную
    if sphere == "другое":
        await state.set_state(ProfileStates.waiting_for_custom_sphere)
        await callback.message.answer(
            "✍️ *Напиши свою сферу*"
        )
        return

    # Для остальных сфер — идём дальше как обычно
    await state.update_data(sphere=sphere)
    await state.set_state(ProfileStates.waiting_for_level)

    await callback.message.answer(
        "📊 *Вопрос 3/5*\n\n"
        "Какой у тебя текущий уровень?",
        reply_markup=level_keyboard(),
    )

@router.message(ProfileStates.waiting_for_custom_sphere)
async def process_custom_sphere(message: Message, state: FSMContext) -> None:
    custom_sphere = message.text.strip()

    # Простая валидация
    if len(custom_sphere) < 2:
        await message.answer(
            "Пожалуйста, напиши название сферы чуть подробнее\\. "
            "Например: `веб\\-дизайн`, `дата\\-анализ`\\."
        )
        return

    # Сохраняем и переходим к следующему вопросу
    await state.update_data(sphere=custom_sphere)
    await state.set_state(ProfileStates.waiting_for_level)

    await message.answer(
        "📊 *Вопрос 3/5*\n\n"
        "Какой у тебя текущий уровень?",
        reply_markup=level_keyboard(),
    )

@router.callback_query(ProfileStates.waiting_for_level, F.data.startswith("level:"))
async def process_level(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Сохраняет уровень пользователя и спрашивает время в неделю.
    """
    await callback.answer()

    level = callback.data.split(":", maxsplit=1)[1]
    await state.update_data(level=level)
    await state.set_state(ProfileStates.waiting_for_time)

    await callback.message.answer(
        "⏰ *Вопрос 4/5*\n\n"
        "Сколько часов в неделю ты готов\\(а\\) учиться?\n\n"
        "Напиши числом, например: `5`, `8`, `12`\\."
    )


@router.message(ProfileStates.waiting_for_time)
async def process_time(message: Message, state: FSMContext) -> None:
    """
    Сохраняет количество часов в неделю и спрашивает предпочтительный формат.
    """
    raw_hours = message.text.strip() if message.text else ""

    if not raw_hours.isdigit():
        await message.answer("Пожалуйста, напиши число\\. Например: `7`\\.")
        return

    hours = int(raw_hours)

    if hours <= 0 or hours > 80:
        await message.answer(
            "Укажи реалистичное количество часов в неделю: от `1` до `80`\\."
        )
        return

    await state.update_data(hours_per_week=hours)
    await state.set_state(ProfileStates.waiting_for_format)

    await message.answer(
        "🎬 *Вопрос 5/5*\n\n"
        "Какой формат обучения тебе удобнее?",
        reply_markup=format_keyboard(),
    )


@router.callback_query(ProfileStates.waiting_for_format, F.data.startswith("format:"))
async def process_format(
    callback: CallbackQuery,
    state: FSMContext,
    redis: Redis,
    postgresql: AsyncSession
) -> None:
    """
    Завершает сбор профиля, сохраняет данные в Redis и запускает генерацию маршрута.
    """
    await callback.answer()

    format_preference = callback.data.split(":", maxsplit=1)[1]
    await state.update_data(format_preference=format_preference)

    data = await state.get_data()

    profile = UserProfile(
        user_id=callback.from_user.id,
        goal=data["goal"],
        sphere=data["sphere"],
        level=data["level"],
        hours_per_week=int(data["hours_per_week"]),
        format_preference=format_preference,
    )

    with postgresql() as session:
        stmt_for_add = insert(Users).values(
            user_id=callback.from_user.id,
            goal=data["goal"],
            sphere=data["sphere"],
            level=data["level"],
            hours_per_week=int(data["hours_per_week"]),
            format_preference=format_preference,
        )
        await session.execute(stmt_for_add)
        await session.commit()

    await save_profile_to_redis(redis=redis, profile=profile)
    await state.clear()

    await callback.message.answer(
        "✅ Профиль сохранён\\.\n\n"
        "Сейчас сгенерирую персональный маршрут из бесплатных русскоязычных материалов\\."
    )

    await send_generated_roadmap(
        bot=callback.bot,
        chat_id=callback.message.chat.id,
        redis=redis,
        profile=profile,
    )