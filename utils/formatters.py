from typing import Any


MARKDOWN_V2_SPECIAL_CHARS = r"_*[]()~`>#+-=|{}.!"


def escape_markdown(text: str) -> str:
    """
    Экранирует специальные символы Telegram MarkdownV2.
    """
    return "".join(
        f"\\{char}" if char in MARKDOWN_V2_SPECIAL_CHARS else char
        for char in str(text)
    )


def format_resource(resource: dict[str, Any], index: int) -> str:
    """
    Форматирует один ресурс в MarkdownV2.
    """
    title = escape_markdown(resource["title"])
    url = resource["url"]
    resource_type = escape_markdown(resource["type"])
    platform = escape_markdown(resource["platform"])

    return f"{index}\\. [{title}]({url}) — {resource_type}, {platform}"


def format_step_markdown(step: dict[str, Any]) -> str:
    """
    Форматирует шаг маршрута в красивый Telegram MarkdownV2.
    """
    number = escape_markdown(str(step["number"]))
    title = escape_markdown(step["title"])
    why = escape_markdown(step["why"])
    career = escape_markdown(step["career"])

    skills = step.get("skills", [])
    resources = step.get("resources", [])

    skills_text = "\n".join(
        f"• {escape_markdown(skill)}"
        for skill in skills
    )

    resources_text = "\n".join(
        format_resource(resource, index)
        for index, resource in enumerate(resources, start=1)
    )

    return (
        f"📌 *Шаг {number}\\. {title}*\n\n"
        f"💡 *Зачем это нужно:*\n"
        f"{why}\n\n"
        f"🧠 *Навыки:*\n"
        f"{skills_text}\n\n"
        f"🚀 *К чему приближает:*\n"
        f"{career}\n\n"
        f"🔗 *Бесплатные материалы:*\n"
        f"{resources_text}"
    )