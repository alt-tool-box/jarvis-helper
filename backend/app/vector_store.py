"""Vector store management using Chroma."""

from typing import List, Optional
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from config import CHROMA_DIR, EMBEDDING_MODEL, OLLAMA_BASE_URL


class VectorStoreManager:
    """Manages the Chroma vector store for semantic search."""
    
    def __init__(self):
        self._embeddings = None
        self._vector_store = None
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
        )
    
    @property
    def embeddings(self) -> OllamaEmbeddings:
        if self._embeddings is None:
            self._embeddings = OllamaEmbeddings(
                model=EMBEDDING_MODEL,
                base_url=OLLAMA_BASE_URL,
            )
        return self._embeddings
    
    @property
    def vector_store(self) -> Chroma:
        if self._vector_store is None:
            self._vector_store = Chroma(
                persist_directory=str(CHROMA_DIR),
                embedding_function=self.embeddings,
                collection_name="jarvis_knowledge",
            )
        return self._vector_store
    
    def add_documents(self, texts: List[str], metadatas: Optional[List[dict]] = None) -> List[str]:
        documents = []
        for i, text in enumerate(texts):
            metadata = metadatas[i] if metadatas else {}
            doc = Document(page_content=text, metadata=metadata)
            documents.append(doc)
        
        split_docs = self._text_splitter.split_documents(documents)
        return self.vector_store.add_documents(split_docs)
    
    def add_web_content(self, url: str, content: str) -> List[str]:
        metadata = {"source": url, "type": "web_scrape"}
        return self.add_documents([content], [metadata])
    
    def similarity_search(self, query: str, k: int = 4) -> List[Document]:
        return self.vector_store.similarity_search(query, k=k)
    
    def search_with_score(self, query: str, k: int = 4) -> List[tuple]:
        return self.vector_store.similarity_search_with_score(query, k=k)
    
    def get_retriever(self, search_kwargs: Optional[dict] = None):
        search_kwargs = search_kwargs or {"k": 4}
        return self.vector_store.as_retriever(search_kwargs=search_kwargs)
    
    def clear(self):
        self.vector_store.delete_collection()
        self._vector_store = None


vector_store_manager = VectorStoreManager()
