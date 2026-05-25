import json
from pathlib import Path
from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer


COURSES_FILE = Path("courses.json")
CHROMA_DIR = Path("chroma_db")
COLLECTION_NAME = "edu_materials"

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def load_courses() -> list[dict[str, Any]]:
    if not COURSES_FILE.exists():
        raise FileNotFoundError("courses.json не найден. Сначала запусти scrapper.py")

    with COURSES_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError("courses.json должен быть списком материалов")

    return data


def make_document(course: dict[str, Any]) -> str:
    tags = ", ".join(course.get("tags", []))

    return f"""
    Название: {course.get("title", "")}
    Описание: {course.get("description", "")}
    Теги: {tags}
    Источник: {course.get("source", "")}
    Тип материала: {course.get("type", "")}
    Уровень: {course.get("level", "")}
    Длительность: {course.get("duration", "")}
    Язык: {course.get("language", "")}
    Бесплатно: {course.get("free", True)}
    Ссылка: {course.get("url", "")}
    """.strip()


def make_metadata(course: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": course.get("title", ""),
        "url": course.get("url", ""),
        "source": course.get("source", ""),
        "type": course.get("type", ""),
        "level": course.get("level", "any"),
        "language": course.get("language", "ru"),
        "free": bool(course.get("free", True)),
        "tags": ", ".join(course.get("tags", [])),
    }


def build_index() -> None:
    courses = load_courses()

    model = SentenceTransformer(EMBEDDING_MODEL)

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))

    existing_collections = [collection.name for collection in client.list_collections()]
    if COLLECTION_NAME in existing_collections:
        client.delete_collection(COLLECTION_NAME)

    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    documents = []
    metadatas = []
    ids = []

    for index, course in enumerate(courses):
        title = course.get("title")
        url = course.get("url")

        if not title or not url:
            continue

        documents.append(make_document(course))
        metadatas.append(make_metadata(course))
        ids.append(f"material_{index}")

    embeddings = model.encode(
        documents,
        batch_size=32,
        show_progress_bar=True,
        normalize_embeddings=True,
    ).tolist()

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    print(f"Готово. В индекс добавлено материалов: {len(documents)}")
    print(f"Папка ChromaDB: {CHROMA_DIR.resolve()}")
