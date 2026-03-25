import os
import json
import chromadb
from dotenv import load_dotenv
from openai import OpenAI
from tqdm import tqdm  # progress bar

# Load env variables
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("⚠️ Missing OPENAI_API_KEY in .env file")

# OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

# ChromaDB client (persistent storage)
chroma_client = chromadb.PersistentClient(path="./data/index")
collection = chroma_client.get_or_create_collection(name="cadquery_functions")

# Load CadQuery functions JSON
with open("data\cadquery_functions_grouped.json", "r") as f:
    functions = json.load(f)

def embed_text(text: str):
    """Generate OpenAI embedding for text"""
    response = client.embeddings.create(
        input=text,
        model="text-embedding-3-small"
    )
    return response.data[0].embedding

# Index all functions into Chroma
ids, docs, embeddings, metas = [], [], [], []

print(f"🚀 Indexing {len(functions)} CadQuery functions into ChromaDB...")

for i, func in enumerate(tqdm(functions, desc="Embedding functions")):
    cls = func.get("class", "Workplane")  # default if missing
    name = func.get("name", "")
    sig = func.get("signature", "")
    desc = func.get("description", "")

    text = f"{cls}.{name} {sig} - {desc}"
    emb = embed_text(text)

    ids.append(f"func_{i}")
    docs.append(text)
    embeddings.append(emb)
    metas.append({
        "class": cls,
        "name": name,
        "signature": sig,
        "description": desc
    })

    # Store every 20 items to see progress
    if i % 20 == 0 and i > 0:
        collection.add(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)
        print(f"✅ Stored {i} functions so far...")
        ids, docs, embeddings, metas = [], [], [], []

# Store remaining items
if ids:
    collection.add(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)

print("🎉 Finished! All functions are indexed in ChromaDB.")
