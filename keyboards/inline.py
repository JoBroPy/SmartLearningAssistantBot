from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def start_keyboard() -> InlineKeyboardMarkup:
    """
    Кнопка старта анкетирования.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚀 Начать",
                    callback_data="start_profile",
                )
            ]
        ]
    )


def sphere_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура выбора сферы обучения.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💻 IT", callback_data="sphere:IT"),
                InlineKeyboardButton(text="🎨 Дизайн", callback_data="sphere:дизайн"),
            ],
            [
                InlineKeyboardButton(
                    text="📈 Маркетинг",
                    callback_data="sphere:маркетинг",
                ),
                InlineKeyboardButton(
                    text="🧩 Другое",
                    callback_data="sphere:другое",
                ),
            ],
        ]
    )


def level_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура выбора уровня пользователя.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🌱 Новичок",
                    callback_data="level:новичок",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📚 Есть база",
                    callback_data="level:есть база",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Меняю сферу",
                    callback_data="level:меняю сферу",
                )
            ],
        ]
    )


def format_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура выбора предпочтительного формата обучения.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎥 Видео",
                    callback_data="format:видео",
                ),
                InlineKeyboardButton(
                    text="📄 Статьи",
                    callback_data="format:статьи",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🎓 Курсы",
                    callback_data="format:курсы",
                ),
                InlineKeyboardButton(
                    text="🧠 Всё подряд",
                    callback_data="format:всё подряд",
                ),
            ],
        ]
    )


def step_feedback_keyboard(step_number: int) -> InlineKeyboardMarkup:
    """
    Клавиатура фидбека под каждым шагом маршрута.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Пройдено",
                    callback_data=f"feedback:{step_number}:done",
                ),
                InlineKeyboardButton(
                    text="👎 Не подошло",
                    callback_data=f"feedback:{step_number}:bad",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="😵 Сложно",
                    callback_data=f"feedback:{step_number}:hard",
                ),
                InlineKeyboardButton(
                    text="😴 Просто",
                    callback_data=f"feedback:{step_number}:easy",
                ),
            ],
        ]
    )