"""
scraper.py — сбор бесплатных русскоязычных образовательных материалов.

Источники:
  1. Stepik (публичный API)
  2. Habr (статьи по тегам)
  3. Intuit.ru (курсы)
  4. RuTube (поисковый API — без авторизации)
  5. VK Видео (официальный API — нужен VK_ACCESS_TOKEN)
  6. Заглушка-seed (офлайн-данные на случай если API недоступен)

Настройка VK API:
  1. Зайди на https://vk.com/dev → «Создать приложение» → тип «Standalone»
  2. В настройках приложения скопируй Service access key
  3. Задай переменную окружения: export VK_ACCESS_TOKEN=your_token
     или передай напрямую: VK_ACCESS_TOKEN=xxx python scraper.py

Запуск:
  pip install httpx beautifulsoup4 tqdm
  python scraper.py

Результат: courses.json в текущей папке
"""

import asyncio
import json
import os
import time
import re
import logging
from pathlib import Path
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from tqdm import tqdm

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger(__name__)

OUTPUT_FILE = Path("courses.json")

# ─────────────────────────────────────────────────────────────────────────────
# Общая структура курса
# ─────────────────────────────────────────────────────────────────────────────

def make_course(
    title: str,
    url: str,
    description: str,
    tags: list[str],
    source: str,
    course_type: str = "course",
    level: str = "any",
    duration: Optional[str] = None,
) -> dict:
    return {
        "title": title.strip(),
        "url": url.strip(),
        "description": description.strip(),
        "tags": [t.lower().strip() for t in tags],
        "source": source,
        "type": course_type,   # course | article | video | lecture
        "level": level,        # beginner | intermediate | advanced | any
        "duration": duration,
        "free": True,
        "language": "ru",
    }


# ─────────────────────────────────────────────────────────────────────────────
# 1. Stepik API
# ─────────────────────────────────────────────────────────────────────────────

STEPIK_API = "https://stepik.org/api/courses"

# Широкие теги — движок сам ищет по ним, потом LLM сортирует
STEPIK_QUERIES = [
    # IT
    "python", "javascript", "frontend", "backend", "data science",
    "machine learning", "sql", "linux", "java", "c++", "web",
    # Дизайн
    "figma", "дизайн", "ux", "ui",
    # Маркетинг
    "маркетинг", "smm", "контент",
    # Прочее
    "английский", "математика", "финансы", "фотография",
]

async def fetch_stepik_page(client: httpx.AsyncClient, page: int, search: str) -> list[dict]:
    try:
        r = await client.get(
            STEPIK_API,
            params={"is_free": "true", "language": "ru", "page": page, "search": search},
            headers={"Accept": "application/json", "User-Agent": "EduBot/1.0"},
            timeout=15,
        )
        if r.status_code != 200:
            return []
        data = r.json()
        courses = []
        for c in data.get("courses", []):
            if not c.get("title"):
                continue
            # Stepik возвращает tags как список int (ID тегов) — фильтруем, оставляем только строки
            raw_tags = c.get("tags", []) or []
            tags = [t for t in raw_tags if isinstance(t, str)]
            tags.append(search)  # поисковый запрос всегда строка
            # Дополнительные читаемые теги из tag_names (если есть в ответе)
            for tn in (c.get("tag_names") or []):
                if isinstance(tn, str):
                    tags.append(tn)
            courses.append(make_course(
                title=c["title"],
                url=f"https://stepik.org/course/{c['id']}",
                description=c.get("summary") or c.get("description") or "",
                tags=tags,
                source="stepik",
                level="any",
            ))
        return courses
    except Exception as e:
        log.warning(f"Stepik error (query={search}, page={page}): {e}")
        return []

async def scrape_stepik(max_pages: int = 3) -> list[dict]:
    log.info("→ Stepik: начинаем сбор...")
    all_courses = []
    seen_urls = set()

    async with httpx.AsyncClient(follow_redirects=True) as client:
        for query in tqdm(STEPIK_QUERIES, desc="Stepik queries"):
            for page in range(1, max_pages + 1):
                courses = await fetch_stepik_page(client, page, query)
                if not courses:
                    break
                for c in courses:
                    if c["url"] not in seen_urls:
                        seen_urls.add(c["url"])
                        all_courses.append(c)
                await asyncio.sleep(0.3)   # уважаем сервер

    log.info(f"  Stepik: собрано {len(all_courses)} уникальных курсов")
    return all_courses


# ─────────────────────────────────────────────────────────────────────────────
# 2. Habr — статьи по хабам
# ─────────────────────────────────────────────────────────────────────────────

HABR_HUBS = [
    ("python", "python"),
    ("javascript", "javascript"),
    ("webdev", "web-разработка"),
    ("machine_learning", "machine learning"),
    ("sql", "sql"),
    ("linux", "linux"),
    ("ui", "ui/ux дизайн"),
    ("career", "карьера в IT"),
    ("gamedev", "gamedev"),
    ("data_science", "data science"),
]

async def scrape_habr_hub(client: httpx.AsyncClient, hub: str, tag: str) -> list[dict]:
    articles = []
    # Habr переехал — /hub/ редиректит на /flows/ или другие пути
    urls_to_try = [
        f"https://habr.com/ru/flows/{hub}/articles/",
        f"https://habr.com/ru/hub/{hub}/articles/",
    ]
    try:
        html = None
        for url in urls_to_try:
            r = await client.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept-Language": "ru-RU,ru;q=0.9",
                    "Accept": "text/html,application/xhtml+xml",
                },
                timeout=20,
            )
            if r.status_code == 200 and len(r.text) > 1000:
                html = r.text
                break

        if not html:
            log.debug(f"Habr: нет HTML для hub={hub}")
            return []

        soup = BeautifulSoup(html, "html.parser")

        # Habr обновил вёрстку — пробуем несколько вариантов селекторов
        article_els = (
            soup.select("article.tm-articles-list__item") or
            soup.select("div.tm-articles-list article") or
            soup.select("article[id]")
        )

        for article in article_els[:10]:
            title_el = (
                article.select_one("a.tm-title__link") or
                article.select_one("h2 a") or
                article.select_one("h1 a")
            )
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if not title:
                continue
            href = title_el.get("href", "")
            if not href:
                continue
            if not href.startswith("http"):
                href = "https://habr.com" + href
            desc_el = (
                article.select_one(".article-formatted-body") or
                article.select_one(".tm-article-snippet__lead") or
                article.select_one("p")
            )
            desc = desc_el.get_text(strip=True)[:300] if desc_el else ""
            articles.append(make_course(
                title=title,
                url=href,
                description=desc,
                tags=[tag, "статья", "habr"],
                source="habr",
                course_type="article",
            ))
    except Exception as e:
        log.warning(f"Habr error (hub={hub}): {e}")
    return articles

async def scrape_habr() -> list[dict]:
    log.info("→ Habr: начинаем сбор статей...")
    all_articles = []
    # follow_redirects=True — обязательно, Habr отдаёт 301
    async with httpx.AsyncClient(follow_redirects=True) as client:
        tasks = [scrape_habr_hub(client, hub, tag) for hub, tag in HABR_HUBS]
        results = await asyncio.gather(*tasks)
        for r in results:
            all_articles.extend(r)
    log.info(f"  Habr: собрано {len(all_articles)} статей")
    return all_articles


# ─────────────────────────────────────────────────────────────────────────────
# 3. Intuit.ru — каталог курсов
# ─────────────────────────────────────────────────────────────────────────────

async def scrape_intuit() -> list[dict]:
    log.info("→ Intuit.ru: начинаем сбор...")
    courses = []
    seen_urls = set()

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            verify=False,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ru-RU,ru;q=0.9",
            }
        ) as client:
            for page in range(1, 5):
                url = f"https://intuit.ru/studies/courses/?page={page}"
                r = await client.get(url, timeout=20)

                if r.status_code != 200:
                    log.debug(f"Intuit HTTP {r.status_code} on page {page}")
                    break

                soup = BeautifulSoup(r.text, "html.parser")

                links = soup.select("a[href*='/studies/courses/']")

                page_count = 0

                for a in links:
                    title = a.get_text(" ", strip=True)
                    href = a.get("href", "")

                    if not title or len(title) < 4:
                        continue

                    if "/lecture/" in href:
                        continue

                    if not href.startswith("http"):
                        href = "https://intuit.ru" + href

                    # Оставляем только страницы курсов
                    if "/studies/courses/" not in href:
                        continue

                    clean_url = href.rstrip("/")
                    if clean_url in seen_urls:
                        continue

                    seen_urls.add(clean_url)
                    page_count += 1

                    courses.append(make_course(
                        title=title,
                        url=clean_url,
                        description="",
                        tags=["intuit", "курс"],
                        source="intuit",
                    ))

                log.info(f"  Intuit page {page}: найдено {page_count} курсов")

                if page_count == 0:
                    break

                await asyncio.sleep(0.6)

    except Exception as e:
        log.warning(f"Intuit error: {e}")

    log.info(f"  Intuit: собрано {len(courses)} курсов")
    return courses


# ─────────────────────────────────────────────────────────────────────────────
# 4. Seed-данные (офлайн, всегда доступны)
#    Используются как база даже если все источники недоступны
# ─────────────────────────────────────────────────────────────────────────────

SEED_COURSES = [
    make_course("Поколение Python: курс для начинающих", "https://stepik.org/course/58852",
                "Курс для тех, кто хочет научиться программировать на Python с нуля.",
                ["python", "beginner", "программирование"], "stepik", level="beginner"),
    make_course("Python: основы и применение", "https://stepik.org/course/512",
                "Основы Python, структуры данных, функции и работа с файлами.",
                ["python", "intermediate", "программирование"], "stepik", level="intermediate"),
    make_course("Веб-разработка для начинающих: HTML и CSS", "https://stepik.org/course/38959",
                "Создание веб-страниц с нуля: HTML5, CSS3, адаптивная верстка.",
                ["html", "css", "frontend", "beginner", "веб"], "stepik", level="beginner"),
    make_course("JavaScript для начинающих", "https://stepik.org/course/2223",
                "Основы JS: переменные, функции, DOM, события.",
                ["javascript", "frontend", "beginner"], "stepik", level="beginner"),
    make_course("Основы SQL", "https://stepik.org/course/551",
                "Базы данных, SQL-запросы, JOIN, агрегация.",
                ["sql", "базы данных", "beginner"], "stepik", level="beginner"),
    make_course("Введение в Linux", "https://stepik.org/course/73",
                "Командная строка, файловая система, скрипты bash.",
                ["linux", "bash", "beginner"], "stepik", level="beginner"),
    make_course("Machine Learning (Яндекс + ШАД)", "https://stepik.org/course/4852",
                "Классическое машинное обучение: регрессия, классификация, кластеризация.",
                ["machine learning", "data science", "intermediate"], "stepik", level="intermediate"),
    make_course("Нейронные сети и компьютерное зрение", "https://stepik.org/course/50352",
                "Deep Learning, CNN, PyTorch на практических задачах.",
                ["deep learning", "pytorch", "computer vision", "advanced"], "stepik", level="advanced"),
    make_course("Основы статистики (часть 1)", "https://stepik.org/course/76",
                "Описательная статистика, вероятность, проверка гипотез.",
                ["статистика", "data science", "математика", "beginner"], "stepik", level="beginner"),
    make_course("Введение в Data Science и машинное обучение", "https://stepik.org/course/4852",
                "Полный путь от данных до модели: pandas, sklearn, визуализация.",
                ["data science", "python", "intermediate"], "stepik", level="intermediate"),
    make_course("Git: быстрый старт", "https://stepik.org/course/3145",
                "Основы контроля версий: ветки, коммиты, GitHub.",
                ["git", "github", "devops", "beginner"], "stepik", level="beginner"),
    make_course("Основы Java", "https://stepik.org/course/187",
                "Синтаксис Java, ООП, коллекции, потоки.",
                ["java", "oop", "beginner"], "stepik", level="beginner"),
    make_course("C++ для начинающих", "https://stepik.org/course/7",
                "Базовый синтаксис C++, указатели, структуры данных.",
                ["c++", "программирование", "beginner"], "stepik", level="beginner"),
    make_course("Введение в маркетинг", "https://stepik.org/course/33756",
                "Основы маркетинга: сегменты, позиционирование, каналы.",
                ["маркетинг", "beginner", "бизнес"], "stepik", level="beginner"),
    make_course("SMM и продвижение в соцсетях", "https://stepik.org/course/48622",
                "Создание контента, таргетинг, аналитика ВКонтакте и Telegram.",
                ["smm", "маркетинг", "соцсети", "beginner"], "stepik", level="beginner"),
    make_course("Основы UX/UI дизайна", "https://stepik.org/course/103571",
                "Figma, прототипирование, пользовательские сценарии.",
                ["дизайн", "figma", "ui", "ux", "beginner"], "stepik", level="beginner"),
    make_course("Графический дизайн: основы", "https://stepik.org/course/50216",
                "Теория цвета, типографика, композиция.",
                ["дизайн", "графика", "beginner"], "stepik", level="beginner"),
    make_course("Основы финансовой грамотности", "https://stepik.org/course/87","Личные финансы, бюджет, инвестиции, кредиты.",
                ["финансы", "личные финансы", "beginner"], "stepik", level="beginner"),
    make_course("Английский язык для начинающих", "https://stepik.org/course/76042",
                "Базовая грамматика, произношение, лексика уровня A1-A2.",
                ["английский", "языки", "beginner"], "stepik", level="beginner"),
    make_course("Математика для Data Science", "https://stepik.org/course/97247",
                "Линейная алгебра, матанализ, вероятность для ML.",
                ["математика", "data science", "intermediate"], "stepik", level="intermediate"),
    make_course("Основы кибербезопасности", "https://stepik.org/course/49096",
                "Угрозы, защита данных, основы сетевой безопасности.",
                ["кибербезопасность", "безопасность", "beginner"], "stepik", level="beginner"),
    make_course("Основы проектного менеджмента", "https://stepik.org/course/100210",
                "Agile, Scrum, управление задачами, Jira.",
                ["менеджмент", "scrum", "agile", "beginner"], "stepik", level="beginner"),
    make_course("Фотография: базовый курс", "https://stepik.org/course/1839",
                "Настройки камеры, композиция, свет, постобработка.",
                ["фотография", "творчество", "beginner"], "stepik", level="beginner"),
    make_course("3D-моделирование в Blender", "https://stepik.org/course/60314",
                "Создание 3D-объектов, материалы, рендер.",
                ["3d", "blender", "дизайн", "beginner"], "stepik", level="beginner"),
    make_course("Основы Excel и Google Таблиц", "https://stepik.org/course/129",
                "Формулы, сводные таблицы, графики, макросы.",
                ["excel", "таблицы", "аналитика", "beginner"], "stepik", level="beginner"),
]


# ─────────────────────────────────────────────────────────────────────────────
# 4. RuTube — поисковый API (без авторизации)
# ─────────────────────────────────────────────────────────────────────────────
#
# RuTube отдаёт JSON по endpoint'у поиска. Авторизация не нужна.
# Фильтруем по длине (>= 10 мин) чтобы отсечь клипы и оставить учебные видео.

RUTUBE_SEARCH_API = "https://rutube.ru/api/search/video/"

RUTUBE_QUERIES = [
    "python курс для начинающих",
    "javascript обучение",
    "html css верстка",
    "machine learning курс",
    "data science обучение",
    "sql базы данных",
    "linux для начинающих",
    "дизайн figma курс",
    "маркетинг обучение",
    "английский язык уроки",
    "java программирование",
    "c++ с нуля",
    "git github обучение",
    "photoshop уроки",
    "unity gamedev курс",
    "финансовая грамотность",
    "excel обучение",
    "smm продвижение",
    "php веб разработка",
    "react js курс",
]

# Минимальная длина видео в секундах (10 минут — отсекаем shorts и клипы)
RUTUBE_MIN_DURATION_SEC = 600


async def fetch_rutube_page(client: httpx.AsyncClient, query: str, page: int) -> list[dict]:
    try:
        r = await client.get(
            RUTUBE_SEARCH_API,
            params={"query": query, "page": page, "format": "json"},
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            timeout=15,
        )
        if r.status_code != 200:
            log.debug(f"RuTube HTTP {r.status_code} for query={query}")
            return []

        data = r.json()
        results = data.get("results", [])
        videos = []

        for item in results:
            duration = item.get("duration") or 0
            if duration < RUTUBE_MIN_DURATION_SEC:
                continue  # пропускаем короткие видео

            video_id = item.get("id", "")
            url = f"https://rutube.ru/video/{video_id}/" if video_id else item.get("url", "")
            if not url:
                continue

            title = item.get("title", "").strip()
            description = (item.get("description") or "")[:300].strip()

            # Тематические теги из запроса + тип
            tags = [query.split()[0], "видео", "rutube"]
            if "курс" in query or "обучение" in query:
                tags.append("курс")

            videos.append(make_course(
                title=title,
                url=url,
                description=description,
                tags=tags,
                source="rutube",
                course_type="video",
                duration=f"{duration // 60} мин",
            ))

        return videos

    except Exception as e:
        log.warning(f"RuTube error (query={query!r}, page={page}): {e}")
        return []


async def scrape_rutube(max_pages: int = 2) -> list[dict]:
    log.info("→ RuTube: начинаем сбор видео...")
    all_videos: list[dict] = []
    seen_urls: set[str] = set()

    async with httpx.AsyncClient(follow_redirects=True) as client:
        for query in tqdm(RUTUBE_QUERIES, desc="RuTube queries"):
            for page in range(1, max_pages + 1):
                videos = await fetch_rutube_page(client, query, page)
                if not videos:
                    break
                for v in videos:
                    if v["url"] not in seen_urls:
                        seen_urls.add(v["url"])
                        all_videos.append(v)
            await asyncio.sleep(0.4)

    log.info(f"  RuTube: собрано {len(all_videos)} видео")
    return all_videos


# ─────────────────────────────────────────────────────────────────────────────
# 5. VK Видео — официальный API
# ─────────────────────────────────────────────────────────────────────────────
#
# Нужен VK access token (бесплатно):
#   1. vk.com/dev → Создать приложение → Standalone
#   2. Скопировать Service access key
#   3. export VK_ACCESS_TOKEN=your_token
#
# API docs: https://dev.vk.com/method/video.search

VK_API_BASE = "https://api.vk.com/method"
VK_API_VERSION = "5.199"

VK_QUERIES = [
    "python программирование",
    "javascript обучение",
    "html css верстка",
    "машинное обучение курс",
    "data science",
    "sql обучение",
    "linux основы",
    "ui ux дизайн",
    "smm маркетинг",
    "английский язык A1 A2",
    "java с нуля",
    "git основы",
    "excel google таблицы",
    "photoshop основы",
    "unity разработка игр",
    "react vue курс",
    "docker kubernetes",
    "kotlin android",
    "swift ios разработка",
    "финансы инвестиции",
    "фотография для начинающих",
    "блендер 3d моделирование",
]

VK_MIN_DURATION_SEC = 600  # те же 10 минут


async def fetch_vk_page(
    client: httpx.AsyncClient,
    token: str,
    query: str,
    offset: int = 0,
    count: int = 20,
) -> list[dict]:
    try:
        r = await client.get(
            f"{VK_API_BASE}/video.search",
            params={
                "q": query,
                "count": count,
                "offset": offset,
                "filters": "long",     # только длинные видео
                "search_own": 0,
                "access_token": token,
                "v": VK_API_VERSION,
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        if r.status_code != 200:
            return []

        data = r.json()
        if "error" in data:
            log.warning(f"VK API error: {data['error'].get('error_msg')}")
            return []

        items = data.get("response", {}).get("items", [])
        videos = []

        for item in items:
            duration = item.get("duration", 0)
            if duration < VK_MIN_DURATION_SEC:
                continue

            owner_id = item.get("owner_id", "")
            video_id = item.get("id", "")
            url = f"https://vk.com/video{owner_id}_{video_id}"

            title = (item.get("title") or "").strip()
            description = (item.get("description") or "")[:300].strip()

            # Пробуем вытащить теги из названия
            tags = [query.split()[0], "видео", "vk"]
            if any(w in query for w in ["курс", "обучение", "урок", "основы"]):
                tags.append("курс")

            videos.append(make_course(
                title=title,
                url=url,
                description=description,
                tags=tags,
                source="vk_video",
                course_type="video",
                duration=f"{duration // 60} мин",
            ))

        return videos

    except Exception as e:
        log.warning(f"VK error (query={query!r}, offset={offset}): {e}")
        return []


async def scrape_vk_video(token: str, pages: int = 2) -> list[dict]:
    """
    token — VK Service access key.
    pages — количество страниц по 20 результатов (pages=2 → 40 видео на запрос).
    """
    log.info("→ VK Видео: начинаем сбор...")
    all_videos: list[dict] = []
    seen_urls: set[str] = set()

    async with httpx.AsyncClient(follow_redirects=True) as client:
        for query in tqdm(VK_QUERIES, desc="VK queries"):
            for page in range(pages):
                offset = page * 20
                videos = await fetch_vk_page(client, token, query, offset=offset)
                if not videos:
                    break
                for v in videos:
                    if v["url"] not in seen_urls:
                        seen_urls.add(v["url"])
                        all_videos.append(v)
            await asyncio.sleep(0.35)   # VK rate limit ~3 req/sec

    log.info(f"  VK Видео: собрано {len(all_videos)} видео")
    return all_videos


# ─────────────────────────────────────────────────────────────────────────────
# Дедупликация
# ─────────────────────────────────────────────────────────────────────────────

def deduplicate(courses: list[dict]) -> list[dict]:
    seen = set()
    result = []
    for c in courses:
        key = c["url"].rstrip("/")
        if key not in seen:
            seen.add(key)
            result.append(c)
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Нормализация тегов
# ─────────────────────────────────────────────────────────────────────────────

TAG_ALIASES = {
    "питон": "python", "пайтон": "python",
    "js": "javascript", "ts": "typescript",
    "вёрстка": "html", "верстка": "html",
    "ml": "machine learning",
    "dl": "deep learning",
    "базы данных": "sql",
    "бд": "sql",
    "линукс": "linux",
}

def normalize_tags(courses: list[dict]) -> list[dict]:
    for c in courses:
        c["tags"] = list({TAG_ALIASES.get(t, t) for t in c["tags"]})
    return courses


# ─────────────────────────────────────────────────────────────────────────────
# Главная функция
# ─────────────────────────────────────────────────────────────────────────────

async def main():
    all_courses: list[dict] = []

    # Всегда добавляем seed-данные
    # all_courses.extend(SEED_COURSES)
    # log.info(f"Seed-данные загружены: {len(SEED_COURSES)} курсов")

    # Пробуем живые источники
    stepik = await scrape_stepik(max_pages=3)
    all_courses.extend(stepik)

    habr = await scrape_habr()
    all_courses.extend(habr)

    # intuit = await scrape_intuit()
    # all_courses.extend(intuit)

    # RuTube — не требует токена
    rutube = await scrape_rutube(max_pages=2)
    all_courses.extend(rutube)

    # # VK Видео — нужен токен, читаем из переменной окружения
    # vk_token = os.environ.get("VK_ACCESS_TOKEN", "").strip()
    # if vk_token:
    #     vk = await scrape_vk_video(token=vk_token, pages=2)
    #     all_courses.extend(vk)
    # else:
    #     log.warning(
    #         "VK_ACCESS_TOKEN не задан — VK Видео пропущен.\n"
    #         "  Чтобы включить: export VK_ACCESS_TOKEN=your_service_token\n"
    #         "  Получить токен: https://vk.com/dev → Создать приложение → Service access key"
    #     )

    # Очистка
    all_courses = deduplicate(all_courses)
    all_courses = normalize_tags(all_courses)

    # Сохраняем
    OUTPUT_FILE.write_text(
        json.dumps(all_courses, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    log.info(f"\n✅ Готово! Всего курсов: {len(all_courses)}")
    log.info(f"   Файл: {OUTPUT_FILE.resolve()}")

    # Статистика
    by_source: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for c in all_courses:
        by_source[c["source"]] = by_source.get(c["source"], 0) + 1
        by_type[c["type"]] = by_type.get(c["type"], 0) + 1
    log.info(f"   По источникам: {by_source}")
    log.info(f"   По типам: {by_type}")


if __name__ == "__main__":
    asyncio.run(main())