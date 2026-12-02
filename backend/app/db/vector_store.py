import asyncio
import uuid
from pathlib import Path

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter
from pgvector.sqlalchemy import Vector
from sqlalchemy import String, Text, delete, select, text
from sqlalchemy.orm import Mapped, mapped_column

from app.config import settings
from app.db.models import Base
from app.db.session import AsyncSessionLocal, engine

POLICIES_DIR = Path(__file__).resolve().parents[2] / "policies"


class PolicyChunk(Base):
    __tablename__ = "policy_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_file: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    section_title: Mapped[str] = mapped_column(String(256), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(768), nullable=False)


def _get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model="models/text-embedding-004",
        google_api_key=settings.GEMINI_API_KEY,
    )


async def ingest_policies() -> int:
    """Idempotently ingest all Markdown policy files into pgvector."""
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "doc_title"),
            ("##", "section_title"),
        ],
        strip_headers=False,
    )
    embeddings_client = _get_embeddings()

    records: list[PolicyChunk] = []
    for md_path in sorted(POLICIES_DIR.glob("*.md")):
        raw_text = md_path.read_text(encoding="utf-8")
        docs = splitter.split_text(raw_text)
        texts = [doc.page_content for doc in docs]
        if not texts:
            continue

        vectors = await embeddings_client.aembed_documents(texts)
        for doc, vec in zip(docs, vectors):
            section = doc.metadata.get("section_title") or doc.metadata.get("doc_title") or "General"
            records.append(
                PolicyChunk(
                    source_file=md_path.name,
                    section_title=section,
                    content=doc.page_content,
                    embedding=vec,
                )
            )

    async with AsyncSessionLocal() as session:
        await session.execute(delete(PolicyChunk))
        session.add_all(records)
        await session.commit()

    return len(records)


async def search_policies(query: str, top_k: int = 4) -> list[dict[str, str]]:
    """Retrieve top_k relevant policy chunks with exact file and section citations."""
    embeddings_client = _get_embeddings()
    query_vec = await embeddings_client.aembed_query(query)

    async with AsyncSessionLocal() as session:
        stmt = (
            select(PolicyChunk)
            .order_by(PolicyChunk.embedding.cosine_distance(query_vec))
            .limit(top_k)
        )
        result = await session.execute(stmt)
        chunks = result.scalars().all()

    return [
        {
            "source_file": chunk.source_file,
            "section_title": chunk.section_title,
            "content": chunk.content,
        }
        for chunk in chunks
    ]


if __name__ == "__main__":
    count = asyncio.run(ingest_policies())
    print(f"Ingested {count} policy chunks into pgvector.")
