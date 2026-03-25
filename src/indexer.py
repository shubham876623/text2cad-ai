import json
import chromadb
from openai import OpenAI
from dotenv import load_dotenv
import os

# Load API key
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Create chroma client
chroma_client = chromadb.PersistentClient(path="./data/index")
collection = chroma_client.get_or_create_collection(name="cadquery_functions")

def embed(text: str):
    return client.embeddings.create(
        model="text-embedding-3-small",
        input=text
    ).data[0].embedding

def index_data(data):
    for item in data:
        # Convert all fields into text for embedding
        text_content = f"{item['class']}.{item['name']} {item['signature']}\n{item['doc']}"
        vector = embed(text_content)

        collection.add(
            ids=[f"{item['class']}.{item['name']}"],
            documents=[text_content],
            metadatas=[{
                "class": item["class"],
                "name": item["name"],
                "signature": item["signature"],
                "description": item["doc"]
            }],
            embeddings=[vector]
        )

if __name__ == "__main__":
    with open("cadquery_functions.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    index_data(data)
    print("✅ Indexed successfully!")
