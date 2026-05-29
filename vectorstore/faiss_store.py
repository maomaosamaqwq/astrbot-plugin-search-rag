"""
FAISS 向量存储实现
"""

import os
import json
from typing import Dict, List, Optional, Any, Tuple
from astrbot.api import logger

try:
    import faiss
    import numpy as np
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger.warning("FAISS 未安装，向量存储功能将不可用")


class FaissStore:
    """FAISS 向量存储"""

    def __init__(self, config):
        self.config = config
        self.index = None
        self.content_ids: List[int] = []
        self.dimension: int = 768  # 默认维度
        self.persist_directory = config.persist_directory

        # 确保目录存在
        os.makedirs(self.persist_directory, exist_ok=True)

    async def initialize(self):
        """初始化向量存储"""
        if not FAISS_AVAILABLE:
            logger.warning("FAISS 不可用，跳过初始化")
            return

        try:
            # 尝试加载已有索引
            await self._load_index()
            logger.info("FAISS 向量存储初始化完成")

        except Exception as e:
            logger.error(f"初始化 FAISS 失败: {e}")
            # 创建新的空索引
            self._create_empty_index()

    def _create_empty_index(self):
        """创建空索引"""
        if not FAISS_AVAILABLE:
            return

        # 根据配置创建索引
        index_type = self.config.index_type

        if index_type == "flat":
            self.index = faiss.IndexFlatL2(self.dimension)
        elif index_type == "ivf":
            # IVF 索引需要训练，这里简化处理
            quantizer = faiss.IndexFlatL2(self.dimension)
            self.index = faiss.IndexIVFFlat(quantizer, self.dimension, 100)
        elif index_type == "hnsw":
            self.index = faiss.IndexHNSWFlat(self.dimension, 32)
        else:
            self.index = faiss.IndexFlatL2(self.dimension)

        self.content_ids = []

    async def add_vector(self, content_id: int, vector: List[float]):
        """添加向量"""
        if not FAISS_AVAILABLE or not self.index:
            return

        try:
            # 转换为 numpy 数组
            vector_np = np.array([vector], dtype=np.float32)

            # 添加到索引
            self.index.add(vector_np)

            # 记录内容 ID
            self.content_ids.append(content_id)

            # 保存索引
            await self._save_index()

        except Exception as e:
            logger.error(f"添加向量失败: {e}")

    async def add_vectors_batch(self, content_ids: List[int], vectors: List[List[float]]):
        """批量添加向量"""
        if not FAISS_AVAILABLE or not self.index:
            return

        try:
            # 转换为 numpy 数组
            vectors_np = np.array(vectors, dtype=np.float32)

            # 添加到索引
            self.index.add(vectors_np)

            # 记录内容 ID
            self.content_ids.extend(content_ids)

            # 保存索引
            await self._save_index()

        except Exception as e:
            logger.error(f"批量添加向量失败: {e}")

    async def search(self, query_vector: List[float], top_k: int = 5) -> List[Tuple[int, float]]:
        """
        搜索相似向量

        Args:
            query_vector: 查询向量
            top_k: 返回结果数量

        Returns:
            [(content_id, distance), ...]
        """
        if not FAISS_AVAILABLE or not self.index:
            return []

        try:
            # 转换为 numpy 数组
            query_np = np.array([query_vector], dtype=np.float32)

            # 搜索
            k = min(top_k, self.index.ntotal)
            if k == 0:
                return []

            distances, indices = self.index.search(query_np, k)

            # 映射回内容 ID
            results = []
            for dist, idx in zip(distances[0], indices[0]):
                if 0 <= idx < len(self.content_ids):
                    content_id = self.content_ids[idx]
                    results.append((content_id, float(dist)))

            return results

        except Exception as e:
            logger.error(f"向量搜索失败: {e}")
            return []

    async def remove_vector(self, content_id: int):
        """删除向量（标记删除，需要重建索引）"""
        if content_id in self.content_ids:
            idx = self.content_ids.index(content_id)
            self.content_ids[idx] = -1  # 标记为已删除

    async def rebuild_index(self, all_vectors: List[Tuple[int, List[float]]]):
        """重建索引"""
        if not FAISS_AVAILABLE:
            return

        try:
            self._create_empty_index()

            if all_vectors:
                ids = [v[0] for v in all_vectors]
                vectors = [v[1] for v in all_vectors]

                vectors_np = np.array(vectors, dtype=np.float32)
                self.index.add(vectors_np)
                self.content_ids = ids

            await self._save_index()
            logger.info(f"索引重建完成，共 {len(self.content_ids)} 条记录")

        except Exception as e:
            logger.error(f"重建索引失败: {e}")

    async def _save_index(self):
        """保存索引到文件"""
        if not FAISS_AVAILABLE or not self.index:
            return

        try:
            index_path = os.path.join(self.persist_directory, "faiss_index.bin")
            ids_path = os.path.join(self.persist_directory, "content_ids.json")

            # 保存索引
            faiss.write_index(self.index, index_path)

            # 保存内容 ID 映射
            with open(ids_path, "w", encoding="utf-8") as f:
                json.dump(self.content_ids, f)

        except Exception as e:
            logger.error(f"保存索引失败: {e}")

    async def _load_index(self):
        """从文件加载索引"""
        if not FAISS_AVAILABLE:
            return

        try:
            index_path = os.path.join(self.persist_directory, "faiss_index.bin")
            ids_path = os.path.join(self.persist_directory, "content_ids.json")

            if os.path.exists(index_path) and os.path.exists(ids_path):
                # 加载索引
                self.index = faiss.read_index(index_path)

                # 加载内容 ID 映射
                with open(ids_path, "r", encoding="utf-8") as f:
                    self.content_ids = json.load(f)

                self.dimension = self.index.d
                logger.info(f"已加载索引，共 {len(self.content_ids)} 条记录")
            else:
                self._create_empty_index()

        except Exception as e:
            logger.error(f"加载索引失败: {e}")
            self._create_empty_index()

    async def get_stats(self) -> Dict:
        """获取统计信息"""
        return {
            "total_vectors": len(self.content_ids),
            "dimension": self.dimension,
            "index_type": self.config.index_type
        }
