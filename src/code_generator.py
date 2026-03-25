import os
from dotenv import load_dotenv
from openai import OpenAI
from .retriever import retrieve_functions
from .prompt_templates import SYSTEM_PROMPT
# Load env vars
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("⚠️ Missing OPENAI_API_KEY in .env file")

client = OpenAI(api_key=OPENAI_API_KEY)



def generate_code(user_prompt: str, n_context: int = 5):
    docs, metas, _ = retrieve_functions(user_prompt, n_results=n_context)

    context_str = "\n".join(
        [f"{m['class']}.{m['name']} {m['signature']} - {m['description']}"
         for m in metas]
    )

    user_message = f"""
User request: {user_prompt}

Relevant CadQuery functions:
{context_str}

Now generate Python code.
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        temperature=0.2
    )

    code = response.choices[0].message.content.strip()
    print(code)
    return code

if __name__ == "__main__":
    print(generate_code("I want a 2mm circle"))
