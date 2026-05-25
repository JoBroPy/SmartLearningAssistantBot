from aiogram.fsm.state import State, StatesGroup


class ProfileStates(StatesGroup):
    """
    FSM-состояния для последовательного сбора профиля пользователя.
    """

    waiting_for_goal = State()
    waiting_for_sphere = State()
    waiting_for_custom_sphere = State()
    waiting_for_level = State()
    waiting_for_time = State()
    waiting_for_format = State()