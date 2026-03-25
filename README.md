# text2cad_rag_pipeline.py

import os, json, traceback, subprocess
import cadquery as cq
import trimesh
import chromadb
from sentence_transformers import SentenceTransformer
import openai

# ---------------- CONFIG ----------------
DATA_PATH = "data/cadquery_functions_grouped.json"
DB_PATH = "data/index"
MODEL_NAME = "all-MiniLM-L6-v2"
OUT_DIR = "outputs"
os.makedirs(OUT_DIR, exist_ok=True)
openai.api_key = os.getenv("OPENAI_API_KEY")  # set your key in env
# ----------------------------------------

# ---------------- STEP 1: BUILD INDEX ----------------
def build_index():
    with open(DATA_PATH, "r") as f:
        functions = json.load(f)

    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.get_or_create_collection("cadquery_functions")

    embedder = SentenceTransformer(MODEL_NAME)

    ids, texts, metas = [], [], []
    for i, fn in enumerate(functions):
        text = f"{fn['class']}.{fn['name']} {fn['signature']} - {fn['description']}"
        ids.append(str(i))
        texts.append(text)
        metas.append(fn)

    embeddings = embedder.encode(texts).tolist()
    collection.upsert(ids=ids, documents=texts, embeddings=embeddings, metadatas=metas)

    print(f"✅ Indexed {len(functions)} functions into ChromaDB.")
    return collection, embedder

# ---------------- STEP 2: RETRIEVER ----------------
def retrieve_functions(query, collection, embedder, k=3):
    query_emb = embedder.encode([query]).tolist()
    results = collection.query(query_embeddings=query_emb, n_results=k)
    docs = results["documents"][0]
    return "\n".join(docs)

# ---------------- STEP 3: LLM CODE GENERATOR ----------------
SYSTEM_PROMPT = """You are an expert CadQuery assistant.
Rules:
- Generate valid Python CadQuery code only.
- The final object must be stored in variable `result`.
- Do not explain, just return code.
"""

def generate_code(user_prompt, retrieved):
    response = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"""
User request:
{user_prompt}

Relevant CadQuery functions:
{retrieved}

Generate correct CadQuery Python code.
"""}
        ],
        temperature=0
    )
    return response["choices"][0]["message"]["content"]

def fix_code(user_prompt, bad_code, error_msg):
    response = openai.ChatCompletion.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a CadQuery coding assistant. Fix errors in code."},
            {"role": "user", "content": f"""
User request:
{user_prompt}

Previous code attempt:
{bad_code}

Error message:
{error_msg}

Return corrected CadQuery code (only).
"""}
        ],
        temperature=0
    )
    return response["choices"][0]["message"]["content"]

# ---------------- STEP 4: EXECUTOR ----------------
def execute_code(code, out_dir=OUT_DIR):
    step_file = os.path.join(out_dir, "output.step")
    png_file = os.path.join(out_dir, "preview.png")

    local_vars = {"cq": cq, "result": None}
    try:
        exec(code, {}, local_vars)
        result = local_vars.get("result")

        if result is None:
            raise ValueError("No `result` object created.")

        # Export STEP
        cq.exporters.export(result, step_file)

        # Export PNG using trimesh
        stl_path = os.path.join(out_dir, "temp.stl")
        cq.exporters.export(result, stl_path)
        mesh = trimesh.load(stl_path)
        scene = mesh.scene()
        png = scene.save_image(resolution=(600, 600))
        with open(png_file, "wb") as f:
            f.write(png)

        return {"status": "success", "step": step_file, "png": png_file}

    except Exception as e:
        return {"status": "error", "error": traceback.format_exc()}

# ---------------- STEP 5: SELF-CORRECTING PIPELINE ----------------
def run_pipeline(user_prompt, max_retries=3):
    collection, embedder = build_index()
    retrieved = retrieve_functions(user_prompt, collection, embedder)
    code = generate_code(user_prompt, retrieved)

    for attempt in range(max_retries):
        print(f"\n⚡ Attempt {attempt+1}: Running generated code...\n")
        result = execute_code(code)

        if result["status"] == "success":
            print("✅ Success!")
            return {"code": code, **result}

        else:
            print("❌ Error:\n", result["error"])
            code = fix_code(user_prompt, code, result["error"])

    return {"status": "failed", "error": result["error"]}

# ---------------- RUN EXAMPLE ----------------
if __name__ == "__main__":
    prompt = "Make a cube 10mm with a central hole"
    output = run_pipeline(prompt)

    if output["status"] == "success":
        print("Final Code:\n", output["code"])
        print("STEP File:", output["step"])
        print("PNG Preview:", output["png"])
    else:
        print("Pipeline failed after retries:", output["error"])
