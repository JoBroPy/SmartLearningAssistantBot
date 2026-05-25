from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer


CHROMA_DIR = "chroma_db"
COLLECTION_NAME = "edu_materials"
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


model = SentenceTransformer(EMBEDDING_MODEL)

client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_collection(name=COLLECTION_NAME)


def build_rag_query(profile: dict[str, Any]) -> str:
    return f"""
    Цель пользователя: {profile.get("goal", "")}
    Интересы: {profile.get("interests", "")}
    Текущий уровень: {profile.get("level", "")}
    Опыт: {profile.get("experience", "")}
    Навыки: {profile.get("skills", "")}
    Ограничения по времени: {profile.get("time_per_day", "")}
    Предпочтительный формат обучения: {profile.get("format_preference", "")}
    Нужны бесплатные русскоязычные образовательные материалы.
    """.strip()


def retrieve_materials(profile: dict[str, Any], limit: int = 10) -> list[dict[str, Any]]:
    query = build_rag_query(profile)

    query_embedding = model.encode(
        [query],
        normalize_embeddings=True,
    ).tolist()[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=limit,
        where={
            "$and": [
                {"free": {"$eq": True}},
                {"language": {"$eq": "ru"}},
            ]
        },
    )

    materials = []

    metadatas = results.get("metadatas", [[]])[0]
    documents = results.get("documents", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for index, metadata in enumerate(metadatas):
        materials.append({
            "title": metadata.get("title"),
            "url": metadata.get("url"),
            "source": metadata.get("source"),
            "type": metadata.get("type"),
            "level": metadata.get("level"),
            "tags": metadata.get("tags"),
            "document": documents[index],
            "distance": distances[index] if distances else None,
        })

    return materials


# if __name__ == "__main__":
#     test_profile = {
#         "goal": "стать frontend-разработчиком",
#         "interests": "сайты, интерфейсы, React",
#         "level": "beginner",
#         "experience": "немного знаю HTML и CSS",
#         "skills": "HTML, CSS",
#         "time_per_day": "1 час в день",
#         "format_preference": "видео и практические курсы",
#     }
#
#     materials = retrieve_materials(test_profile, limit=5)
#
#     for item in materials:
#         print("-" * 80)
#         print(item["title"])
#         print(item["url"])
#         print(item["source"], item["type"], item["level"])
#         print(item["tags"])