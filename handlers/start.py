from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from keyboards.inline import start_keyboard
from states.profile_states import ProfileStates


router = Router(name="start")


@router.message(CommandStart())
async def start_command(message: Message) -> None:
    """
    Обработчик команды /start.
    Показывает приветствие и кнопку начала анкетирования.
    """
    text = (
        "👋 *Привет\\!*\n\n"
        "Я помогу построить персональный образовательный маршрут "
        "из бесплатных русскоязычных материалов: Stepik, YouTube, Habr и других источников\\.\n\n"
        "Ответь на несколько вопросов, и я соберу для тебя маршрут на 4–6 этапов\\."
    )

    await message.answer(
        text=text,
        reply_markup=start_keyboard(),
    )


@router.callback_query(lambda callback: callback.data == "start_profile")
async def start_profile(callback: CallbackQuery, state: FSMContext) -> None:
    """
    Начинает FSM-диалог сбора профиля пользователя.
    """
    await callback.answer()

    await state.set_state(ProfileStates.waiting_for_goal)

    await callback.message.answer(
        "🎯 *Вопрос 1/5*\n\n"
        "Какая у тебя цель обучения?\n\n"
        "Например: `хочу стать Python\\-разработчиком`, "
        "`хочу изучить UX/UI`, `хочу освоить интернет\\-маркетинг`\\."
    )