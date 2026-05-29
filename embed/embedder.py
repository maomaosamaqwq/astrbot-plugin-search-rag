"""
嵌入器 - 调用 AstrBot EmbeddingProvider 进行文本嵌入
"""

from typing import Dict, List, Optional, Any
from astrbot.api import logger


class Embedder:
    """嵌入器"""

    def __init__(self, config, embedding_provider=None):
        self.config = config
        self.embedding_provider = embedding_provider

    def set_provider(self, embedding_provider):
        """设置 Embedding Provider"""
        self.embedding_provider = embedding_provider

    async def embed(self, text: str) -> Optional[List[float]]:
        """
        对单个文本进行嵌入

        Args:
            text: 要嵌入的文本

        Returns:
            嵌入向量
        """
        if not self.config.enabled or not self.embedding_provider:
            return None

        try:
            processed_text = self._preprocess_text(text)
            if not processed_text:
                return None

            embedding = await self.embedding_provider.get_text_embedding(processed_text)
            return embedding

        except Exception as e:
            logger.error(f"文本嵌入失败: {e}")
            return None

    async def embed_batch(self, texts: List[str]) -> List[Optional[List[float]]]:
        """
        批量文本嵌入

        Args:
            texts: 文本列表

        Returns:
            嵌入向量列表
        """
        if not self.config.enabled or not self.embedding_provider:
            return [None] * len(texts)

        try:
            processed_texts = [self._preprocess_text(t) for t in texts]
            valid_texts = [(i, t) for i, t in enumerate(processed_texts) if t]

            if not valid_texts:
                return [None] * len(texts)

            indices, texts_to_embed = zip(*valid_texts)
            embeddings = await self.embedding_provider.get_text_embedding_batch(list(texts_to_embed))

            # 映射回原始顺序
            result = [None] * len(texts)
            for idx, emb in zip(indices, embeddings):
                result[idx] = emb

            return result

        except Exception as e:
            logger.error(f"批量文本嵌入失败: {e}")
            return [None] * len(texts)

    def _preprocess_text(self, text: str) -> str:
        """预处理文本"""
        if not text:
            return ""

        text = " ".join(text.split())

        max_length = self.config.chunk_size
        if len(text) > max_length:
            text = text[:max_length]

        return text

    async def similarity(self, text1: str, text2: str) -> float:
        """计算两个文本的余弦相似度"""
        try:
            embedding1 = await self.embed(text1)
            embedding2 = await self.embed(text2)

            if not embedding1 or not embedding2:
                return 0.0

            return self._cosine_similarity(embedding1, embedding2)

        except Exception as e:
            logger.error(f"计算文本相似度失败: {e}")
            return 0.0

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """计算余弦相似度"""
        try:
            dot_product = sum(a * b for a, b in zip(vec1, vec2))
            norm1 = sum(a * a for a in vec1) ** 0.5
            norm2 = sum(b * b for b in vec2) ** 0.5

            if norm1 == 0 or norm2 == 0:
                return 0.0

            return dot_product / (norm1 * norm2)

        except Exception as e:
            logger.error(f"计算余弦相似度失败: {e}")
            return 0.0
