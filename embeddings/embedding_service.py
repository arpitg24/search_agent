from sentence_transformers import SentenceTransformer


class EmbeddingService:

    def __init__(self):
        self.model = SentenceTransformer("BAAI/bge-large-en-v1.5")

    # GENERATE EMBEDDING
    def generate_embedding(self, text: str):
        return self.model.encode(text, normalize_embeddings=True)
