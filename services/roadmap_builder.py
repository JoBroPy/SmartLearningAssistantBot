import json
from typing import Any

from aiogram.types import InlineKeyboardMarkup

from keyboards.inline import step_feedback_keyboard
from utils.formatters import format_step_markdown


class RoadmapBuilder:
    """
    Сервис для парсинга, валидации и форматирования маршрута.
    """

    @staticmethod
    def parse_and_validate(raw_json: str) -> dict[str, Any]:
        """
        Парсит JSON маршрута и проверяет обязательные поля.
        """
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as error:
            raise ValueError("Claude вернул невалидный JSON маршрута") from error

        if not isinstance(data, dict):
            raise ValueError("Маршрут должен быть JSON-объектом")

        if "summary" not in data or not isinstance(data["summary"], str):
            raise ValueError("В маршруте отсутствует поле summary")

        if "steps" not in data or not isinstance(data["steps"], list):
            raise ValueError("В маршруте отсутствует список steps")

        if not 4 <= len(data["steps"]) <= 6:
            raise ValueError("Маршрут должен содержать 4-6 шагов")

        for index, step in enumerate(data["steps"], start=1):
            RoadmapBuilder.validate_step(step)

            # Нормализуем номер шага, чтобы не зависеть от ответа модели
            step["number"] = index

        return data

    @staticmethod
    def parse_and_validate_step(raw_json: str) -> dict[str, Any]:
        """
        Парсит и валидирует один шаг маршрута.
        """
        try:
            step = json.loads(raw_json)
        except json.JSONDecodeError as error:
            raise ValueError("Claude вернул невалидный JSON шага") from error

        RoadmapBuilder.validate_step(step)

        return step

    @staticmethod
    def validate_step(step: dict[str, Any]) -> None:
        """
        Проверяет структуру одного шага маршрута.
        """
        if not isinstance(step, dict):
            raise ValueError("Шаг должен быть JSON-объектом")

        required_fields = {
            "number": int,
            "title": str,
            "why": str,
            "skills": list,
            "career": str,
            "resources": list,
        }

        for field_name, field_type in required_fields.items():
            if field_name not in step:
                raise ValueError(f"В шаге отсутствует поле {field_name}")

            if not isinstance(step[field_name], field_type):
                raise ValueError(f"Поле {field_name} имеет неверный тип")

        if not step["resources"]:
            raise ValueError("В шаге должен быть хотя бы один ресурс")

        for resource in step["resources"]:
            RoadmapBuilder.validate_resource(resource)

    @staticmethod
    def validate_resource(resource: dict[str, Any]) -> None:
        """
        Проверяет структуру ресурса внутри шага.
        """
        if not isinstance(resource, dict):
            raise ValueError("Ресурс должен быть JSON-объектом")

        required_fields = {
            "title": str,
            "url": str,
            "type": str,
            "platform": str,
        }

        for field_name, field_type in required_fields.items():
            if field_name not in resource:
                raise ValueError(f"В ресурсе отсутствует поле {field_name}")

            if not isinstance(resource[field_name], field_type):
                raise ValueError(f"Поле ресурса {field_name} имеет неверный тип")

    @staticmethod
    def format_step_message(step: dict[str, Any]) -> str:
        """
        Возвращает красивый MarkdownV2-текст для Telegram.
        """
        return format_step_markdown(step)

    @staticmethod
    def step_feedback_keyboard(step_number: int) -> InlineKeyboardMarkup:
        """
        Возвращает inline-клавиатуру фидбека для шага.
        """
        return step_feedback_keyboard(step_number)