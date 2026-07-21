from typing import Optional

from huggingface_hub import AsyncInferenceClient, InferenceClient
from langchain_core.embeddings import Embeddings

from app.conf.app_config import EmbeddingConfig, app_config


class TEIEndpointEmbeddings(Embeddings):
    def __init__(self, endpoint_url: str):
        self.client: InferenceClient = InferenceClient(model=endpoint_url)
        self.async_client: AsyncInferenceClient = AsyncInferenceClient(model=endpoint_url)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        texts = [t.replace("\n", " ") for t in texts]
        responses = self.client.feature_extraction(text=texts)
        return responses.tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        texts = [t.replace("\n", " ") for t in texts]
        responses = await self.async_client.feature_extraction(text=texts)
        return responses.tolist()

    async def aembed_query(self, text: str) -> list[float]:
        return (await self.aembed_documents([text]))[0]


class EmbeddingClientManager:
    def __init__(self, config: EmbeddingConfig):
        self.client: Optional[TEIEndpointEmbeddings] = None
        self.config = config

    def _get_url(self):
        return f"http://{self.config.host}:{self.config.port}"

    def init(self):
        self.client = TEIEndpointEmbeddings(endpoint_url=self._get_url())


embedding_client_manager = EmbeddingClientManager(app_config.embedding)
