from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.ai_engine.document_parser import DocumentChunk
from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode

COLLECTION_NAME = "course_knowledge_chunks"
DEFAULT_LOCAL_DIM = 384

_CJK_STOPWORDS = set(
    "的了是在有和与及或也都很就都把被给到从为对于对中上下里这那你我他她它们么吗呢吧啊哦呀"
    "什么怎么如何为何为什么请问可以能够需要一个一些这些那些自己以及因为所以但是如果并且请帮"
    "解释说明介绍告诉一下要求内容问题关于相关"
    "句回答总结概括简述详细举例具体意思概念存取特点作用区别原因步骤方式方法怎样哪些多少"
)
_QUERY_INSTRUCTION_RE = re.compile(
    r"请?用?(?:一句话|简短地?|简要地?|详细地?|通俗地?|分点|举例|具体地?)?"
    r"(?:回答|解答|解释|说明|总结|概括|简述|介绍|阐述|讲讲|说说|告诉我|帮我看看)"
)
_EN_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "to", "of", "and", "or",
    "in", "on", "at", "for", "with", "as", "by", "that", "this", "it", "from",
    "what", "how", "why", "which", "who", "can", "do", "does", "did", "not",
}
_EN_WORD_RE = re.compile(r"[a-z0-9_+#]+")
_CJK_SEQ_RE = re.compile(r"[\u4e00-\u9fff]+")


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    course_id: int
    resource_id: int
    chapter_id: int | None
    file_name: str
    page_or_section: str
    similarity: float


class LocalSemanticEmbeddingFunction:
    """Deterministic offline CJK + English n-gram/word hashed semantic embedding (384-dim, L2-normalized).

    Used in local_onnx mode when local ONNX cache is absent so ChromaDB never stalls on HuggingFace downloads.
    """

    def __init__(self, dim: int = DEFAULT_LOCAL_DIM) -> None:
        self.dim = dim

    def extract_tokens(self, text: str) -> dict[str, float]:
        norm_text = (text or "").strip().lower()
        if not norm_text:
            return {}
        token_weights: dict[str, float] = {}
        for word in _EN_WORD_RE.findall(norm_text):
            if word in _EN_STOPWORDS or len(word) < 2:
                continue
            token_weights[f"w:{word}"] = token_weights.get(f"w:{word}", 0.0) + 2.2
            if len(word) >= 4:
                for i in range(len(word) - 2):
                    tri = word[i : i + 3]
                    token_weights[f"c3:{tri}"] = token_weights.get(f"c3:{tri}", 0.0) + 0.6

        for seq in _CJK_SEQ_RE.findall(norm_text):
            filtered = [ch for ch in seq if ch not in _CJK_STOPWORDS]
            for ch in filtered:
                token_weights[f"u:{ch}"] = token_weights.get(f"u:{ch}", 0.0) + 1.0
            for i in range(len(seq) - 1):
                bi = seq[i : i + 2]
                if bi[0] in _CJK_STOPWORDS or bi[1] in _CJK_STOPWORDS:
                    continue
                token_weights[f"b:{bi}"] = token_weights.get(f"b:{bi}", 0.0) + 2.4
            for i in range(len(seq) - 2):
                tri = seq[i : i + 3]
                token_weights[f"t:{tri}"] = token_weights.get(f"t:{tri}", 0.0) + 1.8
        return token_weights

    def clean_query_text(self, query: str) -> str:
        cleaned = _QUERY_INSTRUCTION_RE.sub(" ", query or "").strip()
        return cleaned or (query or "").strip()

    def query_coverage_score(self, query: str, doc: str) -> float:
        cleaned_q = self.clean_query_text(query)
        q_all = self.extract_tokens(cleaned_q)
        if not q_all:
            q_all = self.extract_tokens(query)
        if not q_all:
            return 0.0
        d_toks = self.extract_tokens(doc)
        if not d_toks:
            return 0.0

        # Separate atomic tokens (CJK unigrams + English words) and CJK bigrams
        q_atomic = {k: v for k, v in q_all.items() if k.startswith(("u:", "w:"))}
        q_bigrams = {k: v for k, v in q_all.items() if k.startswith("b:")}

        u_total = sum(q_atomic.values())
        u_matched = sum(w for tok, w in q_atomic.items() if tok in d_toks)
        u_cov = (u_matched / u_total) if u_total > 0 else 0.0

        b_total = sum(q_bigrams.values())
        b_matched = sum(w for tok, w in q_bigrams.items() if tok in d_toks)
        b_cov = (b_matched / b_total) if b_total > 0 else u_cov

        # Guard against single accidental character overlap on unrelated texts
        matched_atomic_cnt = sum(1 for tok in q_atomic if tok in d_toks)
        if len(q_atomic) >= 3 and b_matched == 0 and u_cov < 0.5:
            return round(min(0.18, u_cov * 0.4), 4)
        if matched_atomic_cnt == 0:
            return 0.0

        return min(1.0, 0.55 * u_cov + 0.45 * b_cov)

    def _embed_single(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        norm_text = (text or "").strip().lower()
        if not norm_text:
            vec[0] = 1.0
            return vec

        token_weights = self.extract_tokens(norm_text)

        if not token_weights:
            # Fallback to raw chars
            for ch in norm_text[:64]:
                token_weights[f"r:{ch}"] = token_weights.get(f"r:{ch}", 0.0) + 1.0

        for tok, raw_w in token_weights.items():
            # Sublinear TF scaling
            weight = 1.0 + math.log(1.0 + raw_w)
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest[:4], "little")
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            idx = val % self.dim
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 1e-12:
            vec = [v / norm for v in vec]
        else:
            vec[0] = 1.0
        return vec

    def __call__(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_single(t) for t in texts]


class VectorRetriever:
    """ChromaDB-backed persistent vector store with strict course_id isolation and dual embedding modes."""

    def __init__(self, persist_dir: Path | None = None) -> None:
        self._persist_dir = persist_dir
        self._client: Any = None
        self._collection: Any = None
        self._active_dir: Path | None = None
        self._local_embedder = LocalSemanticEmbeddingFunction()
        self._onnx_ef: Any = None
        self._onnx_checked = False

    def reset_client(self, persist_dir: Path | None = None) -> None:
        """Reset cached client and cleanly stop ChromaDB background runtime."""
        if self._client is not None:
            try:
                system = getattr(self._client, "_system", None)
                if system is not None:
                    system.stop()
            except Exception:
                pass
            try:
                self._client.clear_system_cache()
            except Exception:
                pass
        self._persist_dir = persist_dir
        self._client = None
        self._collection = None
        self._active_dir = None

    def _get_persist_dir(self) -> Path:
        if self._persist_dir is not None:
            return self._persist_dir
        return settings.chroma_persist_path

    def _get_collection(self):
        target_dir = self._get_persist_dir()
        if self._collection is not None and self._active_dir == target_dir:
            return self._collection

        import chromadb
        from chromadb.config import Settings as ChromaSettings

        target_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(target_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        self._active_dir = target_dir
        return self._collection

    def _try_get_cached_onnx(self):
        if self._onnx_checked:
            return self._onnx_ef
        self._onnx_checked = True
        try:
            cache_dir = Path.home() / ".cache" / "chroma" / "onnx_models" / "all-MiniLM-L6-v2" / "onnx"
            if cache_dir.exists() and any(cache_dir.iterdir()):
                from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

                self._onnx_ef = ONNXMiniLM_L6_V2()
        except Exception:
            self._onnx_ef = None
        return self._onnx_ef

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        provider = (settings.EMBEDDING_PROVIDER or "local_onnx").strip().lower()
        if provider == "cloud":
            if not settings.EMBEDDING_BASE_URL or not settings.EMBEDDING_API_KEY or not settings.EMBEDDING_MODEL:
                # Graceful fallback to local deterministic encoder when cloud credentials are not configured
                return self._local_embedder(texts)
            return self._embed_cloud(texts)

        # local_onnx mode: use cached ONNX only if already present offline, otherwise deterministic local CJK+EN semantic vectors
        onnx_ef = self._try_get_cached_onnx()
        if onnx_ef is not None:
            try:
                raw = onnx_ef(texts)
                return [[float(x) for x in vec] for vec in raw]
            except Exception:
                pass
        return self._local_embedder(texts)

    def _embed_cloud(self, texts: list[str]) -> list[list[float]]:
        base = settings.EMBEDDING_BASE_URL.rstrip("/")
        url = f"{base}/embeddings" if base.endswith("/v1") else f"{base}/v1/embeddings"
        headers = {
            "Authorization": f"Bearer {settings.EMBEDDING_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.EMBEDDING_MODEL,
            "input": texts,
        }
        last_err: Exception | None = None
        for _attempt in range(2):
            try:
                with httpx.Client(timeout=30.0) as client:
                    resp = client.post(url, headers=headers, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    items = sorted(data["data"], key=lambda x: x.get("index", 0))
                    return [[float(v) for v in item["embedding"]] for item in items]
            except Exception as exc:
                last_err = exc
        raise AppException(
            ErrorCode.AI_SERVICE_UNAVAILABLE,
            f"云端向量化服务调用失败，请检查配置或切换为本地模式（{type(last_err).__name__}）",
        )

    def delete_resource_chunks(self, resource_id: int) -> None:
        try:
            col = self._get_collection()
            col.delete(where={"resource_id": int(resource_id)})
        except Exception:
            pass

    def delete_course_chunks(self, course_id: int) -> None:
        try:
            col = self._get_collection()
            col.delete(where={"course_id": int(course_id)})
        except Exception:
            pass

    def upsert_resource_chunks(
        self,
        *,
        course_id: int,
        resource_id: int,
        chapter_id: int | None,
        file_name: str,
        chunks: list[DocumentChunk],
    ) -> int:
        col = self._get_collection()
        # Clean previous chunks of this resource before re-indexing
        try:
            col.delete(where={"resource_id": int(resource_id)})
        except Exception:
            pass

        if not chunks:
            return 0

        ids = [f"res_{resource_id}_chunk_{c.chunk_index}" for c in chunks]
        documents = [c.text for c in chunks]
        embeddings = self.embed_texts(documents)
        metadatas = [
            {
                "course_id": int(course_id),
                "resource_id": int(resource_id),
                "chapter_id": int(chapter_id) if chapter_id is not None else 0,
                "file_name": str(file_name or ""),
                "page_or_section": str(c.page_or_section or "正文"),
            }
            for c in chunks
        ]
        col.upsert(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
        return len(chunks)

    def search(
        self,
        *,
        course_id: int,
        query: str,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
        resource_id: int | None = None,
        chapter_id: int | None = None,
    ) -> list[RetrievedChunk]:
        if not query or not query.strip():
            return []

        col = self._get_collection()
        if col.count() == 0:
            return []

        k = top_k if top_k is not None else settings.RAG_TOP_K
        threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.RAG_SIMILARITY_THRESHOLD
        )

        conditions: list[dict[str, Any]] = [{"course_id": int(course_id)}]
        if resource_id is not None:
            conditions.append({"resource_id": int(resource_id)})
        if chapter_id is not None:
            conditions.append({"chapter_id": int(chapter_id)})
        where_filter: dict[str, Any] = conditions[0] if len(conditions) == 1 else {"$and": conditions}

        try:
            matched = col.get(where=where_filter, include=[])
            matched_count = len(matched.get("ids") or [])
        except Exception:
            return []
        if matched_count == 0:
            return []

        using_local_fallback = self._is_using_local_fallback()
        query_emb = self.embed_texts([query])[0]
        n_results = min(max(1, k * 2 if using_local_fallback else k), matched_count)
        try:
            res = col.query(
                query_embeddings=[query_emb],
                n_results=n_results,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception:
            return []

        ids_list = (res.get("ids") or [[]])[0]
        docs_list = (res.get("documents") or [[]])[0]
        metas_list = (res.get("metadatas") or [[]])[0]
        dists_list = (res.get("distances") or [[]])[0]

        results: list[RetrievedChunk] = []
        for cid, doc, meta, dist in zip(ids_list, docs_list, metas_list, dists_list):
            if not meta:
                continue
            # Hard double-check course isolation
            if int(meta.get("course_id", -1)) != int(course_id):
                continue
            doc_str = str(doc or "")
            raw_cosine = max(0.0, min(1.0, 1.0 - float(dist)))
            if using_local_fallback:
                cov = self._local_embedder.query_coverage_score(query, doc_str)
                # Blend dense vector cosine with asymmetric query-coverage for natural Chinese queries vs 500-char chunks
                similarity = min(1.0, 0.25 * raw_cosine + 0.75 * cov) if cov > 0 else raw_cosine * 0.5
            else:
                similarity = raw_cosine
            if similarity < threshold:
                continue
            ch_val = int(meta.get("chapter_id", 0))
            results.append(
                RetrievedChunk(
                    chunk_id=str(cid),
                    text=doc_str,
                    course_id=int(meta["course_id"]),
                    resource_id=int(meta["resource_id"]),
                    chapter_id=ch_val if ch_val > 0 else None,
                    file_name=str(meta.get("file_name", "")),
                    page_or_section=str(meta.get("page_or_section", "正文")),
                    similarity=round(similarity, 4),
                )
            )
        results.sort(key=lambda x: x.similarity, reverse=True)
        return results[:k]

    def _is_using_local_fallback(self) -> bool:
        provider = (settings.EMBEDDING_PROVIDER or "local_onnx").strip().lower()
        if provider == "cloud" and settings.EMBEDDING_BASE_URL and settings.EMBEDDING_API_KEY and settings.EMBEDDING_MODEL:
            return False
        return self._try_get_cached_onnx() is None

    def get_chunks_by_filter(
        self,
        *,
        course_id: int,
        resource_id: int | None = None,
        chapter_id: int | None = None,
        limit: int = 24,
    ) -> list[RetrievedChunk]:
        col = self._get_collection()
        if col.count() == 0:
            return []

        conditions: list[dict[str, Any]] = [{"course_id": int(course_id)}]
        if resource_id is not None:
            conditions.append({"resource_id": int(resource_id)})
        if chapter_id is not None:
            conditions.append({"chapter_id": int(chapter_id)})
        where_filter: dict[str, Any] = conditions[0] if len(conditions) == 1 else {"$and": conditions}

        try:
            res = col.get(
                where=where_filter,
                limit=limit,
                include=["documents", "metadatas"],
            )
        except Exception:
            return []

        ids_list = res.get("ids") or []
        docs_list = res.get("documents") or []
        metas_list = res.get("metadatas") or []

        chunks: list[RetrievedChunk] = []
        for cid, doc, meta in zip(ids_list, docs_list, metas_list):
            if not meta or int(meta.get("course_id", -1)) != int(course_id):
                continue
            ch_val = int(meta.get("chapter_id", 0))
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(cid),
                    text=str(doc or ""),
                    course_id=int(meta["course_id"]),
                    resource_id=int(meta["resource_id"]),
                    chapter_id=ch_val if ch_val > 0 else None,
                    file_name=str(meta.get("file_name", "")),
                    page_or_section=str(meta.get("page_or_section", "正文")),
                    similarity=1.0,
                )
            )
        # Preserve original chunk ordering by chunk_id suffix
        def _sort_key(c: RetrievedChunk) -> tuple[int, int]:
            m = re.search(r"res_(\d+)_chunk_(\d+)", c.chunk_id)
            if m:
                return int(m.group(1)), int(m.group(2))
            return c.resource_id, 0

        chunks.sort(key=_sort_key)
        return chunks


vector_retriever = VectorRetriever()
