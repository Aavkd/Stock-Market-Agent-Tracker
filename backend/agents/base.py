import google.generativeai as genai
import openai

def get_settings(conn) -> dict:
    """Returns all settings as a flat dict."""
    cur = conn.cursor()
    cur.execute("SELECT key, value FROM settings")
    return {row["key"]: row["value"] for row in cur.fetchall()}

def call_llm(prompt: str, conn, expect_json: bool = False) -> str:
    """
    Reads llm_provider from settings and invokes the corresponding LLM.
    """
    settings = get_settings(conn)
    provider = settings.get("llm_provider", "gemini")
    
    if expect_json:
        prompt = "Return ONLY valid JSON, no markdown fences.\n" + prompt

    text = ""
    if provider == "gemini":
        genai.configure(api_key=settings.get("gemini_api_key", ""))
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        text = response.text
    elif provider == "openai":
        client = openai.OpenAI(api_key=settings.get("openai_api_key", ""))
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        text = response.choices[0].message.content
        
    if expect_json:
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
    return text
