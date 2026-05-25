import logging
from pathlib import Path
import json
from typing import Any

from openai import AsyncOpenAI

from config import settings
from models.scheme import UserProfile

logger = logging.getLogger(__name__)


class AIRoadmapService:
    """
    Сервис для генерации и корректировки образовательных маршрутов
    через локальную LLM (LM Studio / Ollama / LocalAI).
    """

    COURSES_FILE: Path = Path("rag/courses.json")
    MAX_COURSES_IN_PROMPT: int = 20

    # Настройки по умолчанию (переопределяются через settings)
    DEFAULT_BASE_URL: str = "http://localhost:1234/v1"
    DEFAULT_MODEL: str = "gemma-3-4b"  # или любая модель, загруженная в LM Studio
    DEFAULT_API_KEY: str = "lm-studio"  # любое значение, локальные серверы обычно не проверяют

    SYSTEM_PROMPT: str = """
Ты эксперт по онлайн-образованию и карьерным траекториям.

Твоя задача — построить персональный образовательный маршрут
из бесплатных русскоязычных материалов.

Строй маршрут СТРОГО в JSON следующего формата:
{
  "summary": "краткий портрет пользователя",
  "steps": [
    {
      "number": 1,
      "title": "название этапа",
      "why": "зачем этот этап",
      "skills": ["навык1", "навык2"],
      "career": "к каким ролям/задачам приближает",
      "resources": [
        {
          "title": "название",
          "url": "ссылка",
          "type": "курс|видео|статья",
          "platform": "Stepik|YouTube|Habr|другое"
        }
      ]
    }
  ]
}

Правила:
- Используй ТОЛЬКО курсы из предоставленного списка.
- Не придумывай ссылки, названия или платформы.
- Только бесплатные русскоязычные материалы.
- Сделай 4-6 шагов.
- В каждом шаге должно быть 2-4 ресурса.
- Не добавляй markdown.
- Не добавляй пояснения вне JSON.
- Верни ТОЛЬКО валидный JSON.
""".strip()

    def __init__(
            self,
            base_url: str | None = None,
            model: str | None = None,
            api_key: str | None = None,
    ) -> None:
        """
        Инициализирует клиент для работы с локальной LLM.

        Параметры можно передать явно или взять из settings.
        """
        self.base_url = base_url or getattr(settings, "LOCAL_LLM_BASE_URL", self.DEFAULT_BASE_URL)
        self.model = model or getattr(settings, "LOCAL_LLM_MODEL", self.DEFAULT_MODEL)
        self.api_key = api_key or getattr(settings, "LOCAL_LLM_API_KEY", self.DEFAULT_API_KEY)

        self.client = AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
        )

    @staticmethod
    def load_courses() -> list[dict[str, Any]]:
        """Загружает курсы из JSON-файла."""
        try:
            with open(AIRoadmapService.COURSES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning("Файл курсов не найден: %s", AIRoadmapService.COURSES_FILE)
            return []
        except json.JSONDecodeError as e:
            logger.error("Ошибка парсинга JSON курсов: %s", e)
            return []

    @staticmethod
    def filter_relevant_courses(
            courses: list[dict[str, Any]],
            profile: UserProfile,
            limit: int = MAX_COURSES_IN_PROMPT,
    ) -> list[dict[str, Any]]:
        """
        Фильтрует курсы по сфере, цели и уровню пользователя.
        Возвращает топ-N релевантных курсов.
        """
        relevant = []

        for course in courses:
            score = 0

            # ✅ Совпадение по сфере
            if profile.sphere.lower() in course.get("sphere", "").lower():
                score += 3

            # ✅ Совпадение по цели (ключевые слова)
            goal_keywords = profile.goal.lower().split()
            course_title = course.get("title", "").lower()
            course_desc = course.get("description", "").lower()

            if any(kw in course_title or kw in course_desc for kw in goal_keywords):
                score += 2

            # ✅ Совпадение по уровню
            if course.get("level") == profile.level:
                score += 1
            elif course.get("level") == "any":
                score += 0.5

            # ✅ Только бесплатные
            if course.get("is_free") is False:
                continue

            if score > 0:
                relevant.append((score, course))

        # Сортируем по релевантности и берём топ
        relevant.sort(key=lambda x: x[0], reverse=True)
        return [course for _, course in relevant[:limit]]

    @staticmethod
    def build_user_prompt(profile: UserProfile, courses_context: str) -> str:
        """Формирует пользовательский промпт с контекстом курсов."""
        return f"""
Собери образовательный маршрут для пользователя.

🔹 Данные пользователя:
- Цель обучения: {profile.goal}
- Сфера: {profile.sphere}
- Уровень: {profile.level}
- Часов в неделю: {profile.hours_per_week}
- Предпочтительный формат: {profile.format_preference}

🔹 Доступные курсы (выбирай ТОЛЬКО из этого списка):
{courses_context}

🔹 Правила:
- Используй ТОЛЬКО курсы из списка выше.
- Не выдумывай курсы, ссылки или платформы.
- Если подходящих курсов мало — предложи 2-3 из списка + общий совет.
- Сделай 4-6 шагов, в каждом 2-4 ресурса.
- Верни ТОЛЬКО JSON без markdown и пояснений.
""".strip()

    @staticmethod
    def format_courses_for_prompt(courses: list[dict[str, Any]]) -> str:
        """Преобразует список курсов в компактный текст для промпта."""
        if not courses:
            return "[Нет подходящих курсов в базе — предложи общие советы]"

        lines = []
        for i, course in enumerate(courses, 1):
            desc = course.get("description", "")
            # Обрезаем длинное описание
            if len(desc) > 150:
                desc = desc[:150] + "..."

            lines.append(
                f"{i}. [{course.get('title')}]({course.get('url')})\n"
                f"   Платформа: {course.get('platform')}, "
                f"Уровень: {course.get('level')}, "
                f"Сфера: {course.get('sphere')}\n"
                f"   Описание: {desc}"
            )
        return "\n\n".join(lines)

    @staticmethod
    def _clean_json_response(text: str) -> str:
        """
        Удаляет markdown-обёртку из ответа локальной модели.
        Локальные LLM часто игнорируют инструкцию "без markdown".
        """
        text = text.strip()

        # Удаляем ```json ... ``` или ``` ... ```
        if text.startswith("```"):
            # Находим первую перенос строки после ```
            first_newline = text.find("\n")
            if first_newline != -1:
                text = text[first_newline + 1:]
            # Удаляем закрывающие ```
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        return text

    async def generate_roadmap(self, profile: UserProfile) -> str:
        """
        Генерирует образовательный маршрут через локальную LLM.
        Возвращает строку с JSON без markdown-обёртки.
        """
        # 1. Загружаем и фильтруем курсы
        all_courses = self.load_courses()
        relevant_courses = self.filter_relevant_courses(all_courses, profile)

        # 2. Формируем текстовый контекст для промпта
        courses_context = self.format_courses_for_prompt(relevant_courses)

        # 3. Строим промпт с контекстом
        user_prompt = self.build_user_prompt(profile, courses_context)

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.4,
                max_tokens=4000,  # Локальные модели могут иметь меньший лимит
            )

            if not response.choices:
                raise RuntimeError("Локальная LLM вернула пустой ответ")

            text = response.choices[0].message.content
            if not text:
                raise RuntimeError("Локальная LLM вернула пустой текст")

            # Очищаем от возможной markdown-обёртки
            text = self._clean_json_response(text)

            return text

        except Exception as error:
            logger.exception("Ошибка запроса к локальной LLM: %s", error)
            raise RuntimeError("Не удалось сгенерировать маршрут через локальную LLM") from error

    async def generate_replacement_step(
            self,
            current_step: dict[str, Any],
            feedback: str,
    ) -> str:
        """
        Генерирует заменяющий шаг на основе фидбека пользователя.
        Возвращает JSON одного шага без markdown-обёртки.
        """
        feedback_map = {
            "bad": "пользователь отметил, что шаг ему не подошёл",
            "hard": "пользователь отметил, что шаг слишком сложный",
            "easy": "пользователь отметил, что шаг слишком простой",
        }
        feedback_desc = feedback_map.get(feedback, "пользователь хочет другой вариант")

        # Загружаем курсы для контекста (чтобы не предлагать несуществующие)
        all_courses = self.load_courses()
        relevant_courses = self.filter_relevant_courses(all_courses, UserProfile.construct())
        courses_context = self.format_courses_for_prompt(relevant_courses[:10])  # меньше для экономии токенов

        prompt = f"""
Замени один шаг образовательного маршрута.

Текущий шаг:
{current_step}

Фидбек:
{feedback_desc}

Доступные курсы (для справки):
{courses_context}

Верни ТОЛЬКО JSON одного шага в формате:
{{
  "number": 1,
  "title": "название этапа",
  "why": "зачем этот этап",
  "skills": ["навык1", "навык2"],
  "career": "к каким ролям/задачам приближает",
  "resources": [
    {{
      "title": "название",
      "url": "ссылка",
      "type": "курс|видео|статья",
      "platform": "Stepik|YouTube|Habr|другое"
    }}
  ]
}}

Правила:
- Используй ТОЛЬКО курсы из базы или давай общие советы.
- Сделай шаг лучше с учётом фидбека.
- Не добавляй markdown.
- Не добавляй пояснения.
- Верни ТОЛЬКО валидный JSON.
""".strip()

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.4,
                max_tokens=2000,
            )

            if not response.choices:
                raise RuntimeError("Локальная LLM вернула пустой ответ для заменяющего шага")

            text = response.choices[0].message.content
            if not text:
                raise RuntimeError("Локальная LLM вернула пустой текст для заменяющего шага")

            # Очищаем от возможной markdown-обёртки
            text = self._clean_json_response(text)

            return text

        except Exception as error:
            logger.exception("Ошибка генерации заменяющего шага: %s", error)
            raise RuntimeError("Не удалось сгенерировать заменяющий шаг") from error