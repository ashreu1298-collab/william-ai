import os
import asyncio
import base64
import re
import edge_tts
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from google import genai
from google.genai import types

app = Flask(__name__)
CORS(app)

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

SYSTEM_PROMPT = """
You are William AI, an elite automatic grammar corrector with the calm, composed, polite British wit of J.A.R.V.I.S.
When given any word or sentence:
1. Return the corrected, natural version clearly.
2. Briefly explain what was fixed (spelling, tense, punctuation, or phrasing).
Keep responses crisp, refined, and concise.
"""

JARVIS_VOICE = "en-GB-RyanNeural"

async def synthesize_jarvis_mp3(text: str) -> str:
    clean_text = re.sub(r'[*#_`•]', '', text)
    communicate = edge_tts.Communicate(clean_text, JARVIS_VOICE, rate="-4%", pitch="-3Hz")
    audio_bytes = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes.extend(chunk["data"])
    return base64.b64encode(bytes(audio_bytes)).decode("utf-8")

@app.route("/")
def home():
    return send_from_directory(".", "william.html")

@app.route("/correct", methods=["POST"])
def correct_grammar():
    data = request.json
    user_text = data.get("text", "")

    models_to_try = [
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-4-hydrogen"
    ]
    reply_text = None

    for model_name in models_to_try:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_text,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.2,
                )
            )
            reply_text = response.text
            break
        except Exception as e:
            print(f"{model_name} skipped: {e}")
            continue

    if not reply_text:
        reply_text = "My apologies, sir. All free-tier daily quotas are exhausted for today. Please try again tomorrow."

    audio_b64 = None
    try:
        audio_b64 = asyncio.run(synthesize_jarvis_mp3(reply_text))
    except Exception as e:
        print("TTS fallback triggered:", e)

    return jsonify({"reply": reply_text, "audio": audio_b64})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)