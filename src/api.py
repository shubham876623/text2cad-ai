import os
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
import uvicorn

from .code_generator import generate_code
from .executor import execute_cadquery_code

app = FastAPI(title="Text2CAD RAG API", version="1.0")

class PromptRequest(BaseModel):
    prompt: str

@app.post("/generate")
async def generate_cad(request: Request):
    try:
        # ✅ Try to parse JSON body first
        try:
            data = await request.json()
            prompt = data.get("prompt", "").strip()
        except:
            # ✅ If not JSON, treat as raw text
            body = await request.body()
            prompt = body.decode("utf-8").strip()

        if not prompt:
            return JSONResponse(status_code=400, content={"error": "No prompt provided"})

        # Generate code
        code = generate_code(prompt)
        print(f"\n🤖 Generated Code:\n{code}\n")

        # Execute CadQuery
        step_path, svg_path, png_path = execute_cadquery_code(code, "result")

        if not step_path or not png_path:
            return JSONResponse(status_code=500, content={"error": "Failed to generate CAD"})

        return {
            "message": "✅ CAD generated",
            "cad_code": code,
            "step_file": step_path,
            "svg_file": svg_path,
            "png_file": png_path
        }

    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/download/step")
async def download_step():
    path = "./outputs/result.step"
    if os.path.exists(path):
        return FileResponse(path, media_type="application/step", filename="result.step")
    return JSONResponse(status_code=404, content={"error": "No STEP file found"})

@app.get("/download/png")
async def download_png():
    path = "./outputs/result.png"
    if os.path.exists(path):
        return FileResponse(path, media_type="image/png", filename="result.png")
    return JSONResponse(status_code=404, content={"error": "No PNG file found"})

if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
