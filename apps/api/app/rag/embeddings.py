import asyncio
import math

from app.core.config import Settings


class Embeddings:
    def __init__(self, settings: Settings):
        self.settings, self.model = settings, None
        self.lock = asyncio.Lock()

    async def encode(self, texts: list[str]) -> list[list[float]]:
        async with self.lock:

            def work():
                from sentence_transformers import SentenceTransformer

                if self.model is None:
                    self.model = SentenceTransformer(
                        self.settings.embedding_model, device="cpu", trust_remote_code=False
                    )
                vectors = self.model.encode(
                    texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
                ).tolist()
                if any(len(v) != self.settings.embedding_dimensions for v in vectors):
                    raise ValueError("Embedding dimensions do not match configuration")
                return vectors

            return await asyncio.to_thread(work)


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0
    denominator = math.sqrt(sum(x * x for x in a) * sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / denominator if denominator else 0
