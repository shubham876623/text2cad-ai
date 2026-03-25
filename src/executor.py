import os
import traceback
import openai
import cadquery as cq
from cadquery import exporters
import cairosvg
from PIL import Image

# -----------------------
# SETUP
# -----------------------
openai.api_key = os.getenv("OPENAI_API_KEY")
OUTPUT_DIR = "./outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)


# -----------------------
# HELPERS
# -----------------------
def clean_code(code: str) -> str:
    """Remove ```python fences from LLM code."""
    return code.replace("```python", "").replace("```", "").strip()

def force_white_bg(png_path: str):
    """Ensure PNG has white background."""
    im = Image.open(png_path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    Image.alpha_composite(bg, im).convert("RGB").save(png_path, "PNG")


# -----------------------
# MAIN EXECUTOR
# -----------------------
def execute_cadquery_code(code: str, basename: str = "result"):
    """Run CadQuery code and export STEP, SVG, PNG."""
    code = clean_code(code)

    safe_builtins = {"__import__": __import__, "print": print, "range": range, "len": len}
    safe_globals = {"__builtins__": safe_builtins, "cq": cq, "cadquery": cq, "exporters": exporters}
    safe_locals = {}

    exec(code, safe_globals, safe_locals)
    result = safe_locals.get("result")
    if result is None:
        raise ValueError("No 'result' object created in the code.")

    # Export STEP
    step_path = os.path.join(OUTPUT_DIR, f"{basename}.step")
    exporters.export(result, step_path)

    # Export SVG
    svg_path = os.path.join(OUTPUT_DIR, f"{basename}.svg")
    exporters.export(result, svg_path, exporters.ExportTypes.SVG)

    # Convert SVG to PNG
    png_path = os.path.join(OUTPUT_DIR, f"{basename}.png")
    cairosvg.svg2png(url=svg_path, write_to=png_path, background_color="white")
    force_white_bg(png_path)

    return step_path, svg_path, png_path


# -----------------------
# AUTO-FIX USING LLM
# -----------------------
def ask_llm_to_fix(code: str, error: str) -> str:
    """Ask GPT to fix only the error part in CadQuery code."""
    prompt = f"""
The following CadQuery code gave an error.

### Error
{error}

### Code
{code}

Fix only the part causing this error.
- Use only correct CadQuery functions
- Keep the same design
Return ONLY the fixed code.
"""
    response = openai.ChatCompletion.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3
    )
    return response.choices[0].message["content"]


# -----------------------
# SELF-HEALING LOOP
# -----------------------
def generate_with_retries(initial_code: str, max_retries: int = 3):
    """Try running code, if error → LLM fixes and retry."""
    code = initial_code
    for attempt in range(1, max_retries + 1):
        print(f"\n🛠 Attempt {attempt}")
        try:
            result = execute_cadquery_code(code, basename=f"attempt_{attempt}")
            print("✅ Success!")
            return result
        except Exception:
            err = traceback.format_exc()
            print(f"⚠️ Error:\n{err}")
            if attempt == max_retries:
                raise RuntimeError("❌ Failed after max retries")
            print("🤖 Asking LLM to fix...")
            code = ask_llm_to_fix(code, err)


# -----------------------
# DEMO
# -----------------------
if __name__ == "__main__":
    bad_code = """
import cadquery as cq
rim = cq.Workplane("XY").circle(50).extrude(10)
rim = rim.transformed(translate=(10, 0, 0))  # <-- This is wrong on purpose
result = rim
"""
    generate_with_retries(bad_code)
