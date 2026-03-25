import os
import chromadb
from dotenv import load_dotenv
from openai import OpenAI

# Load env variables
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("⚠️ Missing OPENAI_API_KEY in .env file")

# OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

# ChromaDB client
chroma_client = chromadb.PersistentClient(path="./data/index")
collection = chroma_client.get_or_create_collection(name="cadquery_functions")

def embed_query(query: str):
    """Embed user query with OpenAI embeddings"""
    response = client.embeddings.create(
        input=query,
        model="text-embedding-3-small"
    )
    return response.data[0].embedding

def retrieve_functions(query: str, n_results: int = 5):
    """Search ChromaDB for the most relevant CadQuery functions"""
    query_embedding = embed_query(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    scores = results.get("distances", [[]])[0]

    print(f"\n🔎 Query: {query}")
    for i, (doc, meta, score) in enumerate(zip(docs, metas, scores)):
        print(f"\nResult {i+1}:")
        print(f"  📌 Function: {meta.get('class')}.{meta.get('name')}{meta.get('signature')}")
        print(f"  📖 Description: {meta.get('description')}")
        print(f"  📝 Context: {doc}")
        print(f"  🎯 Score: {score:.4f}")

    return docs, metas, scores

if __name__ == "__main__":
    # Example query
    retrieve_functions("I want a 2mm circle")
