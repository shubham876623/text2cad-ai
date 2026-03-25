from src.build_index import build_index
from src.retriever import retrieve_functions
from src.code_generator import generate_code, fix_code
from src.executor import execute_code

def run_pipeline(user_prompt, max_retries=3):
    collection, embedder = build_index()
    retrieved = retrieve_functions(user_prompt)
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

if __name__ == "__main__":
    prompt = "Make a cube 10mm with a central hole"
    output = run_pipeline(prompt)
    print(output)
