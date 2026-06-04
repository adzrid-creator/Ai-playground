import io
import json
import os
from pathlib import Path

import anthropic
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pypdf import PdfReader

from crossword import build_crossword

app = FastAPI(title="Policy Crossword Generator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).parent / "static"

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class GenerateRequest(BaseModel):
    text: str


@app.get("/")
async def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.post("/api/generate")
async def generate_crossword(req: GenerateRequest):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not set")

    client = anthropic.Anthropic(api_key=api_key)

    system_prompt = (
        "You are a crossword puzzle creator. Given a policy document, extract "
        "12-18 key terms and create clues for each. "
        "Respond ONLY with a valid JSON array of objects, each with 'word' and 'clue' keys. "
        "Requirements for words: uppercase, single words only (no spaces or hyphens), "
        "3-15 characters, directly relevant to the policy content. "
        "Requirements for clues: concise, clear, policy-relevant definitions or descriptions "
        "(do not include the word itself in the clue). "
        "Example format: "
        '[{"word": "COMPLIANCE", "clue": "Adherence to regulations and standards"}, ...]'
    )

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=system_prompt,
            messages=[
                {
                    "role": "user",
                    "content": f"Extract crossword terms and clues from this policy document:\n\n{req.text[:8000]}",
                }
            ],
        )
    except anthropic.APIError as e:
        raise HTTPException(status_code=400, detail=f"Claude API error: {str(e)}")

    raw = ""
    for block in response.content:
        if block.type == "text":
            raw = block.text
            break

    # Parse the JSON array from Claude's response
    try:
        # Strip markdown code fences if present
        text = raw.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
        words_and_clues = json.loads(text)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Failed to parse word list from Claude response",
        )

    if not words_and_clues or not isinstance(words_and_clues, list):
        raise HTTPException(status_code=400, detail="No words extracted from policy")

    # Validate and clean
    cleaned = []
    for item in words_and_clues:
        if isinstance(item, dict) and "word" in item and "clue" in item:
            word = str(item["word"]).upper().strip()
            # Keep only alpha chars
            word = "".join(c for c in word if c.isalpha())
            if 3 <= len(word) <= 15:
                cleaned.append({"word": word, "clue": str(item["clue"]).strip()})

    if not cleaned:
        raise HTTPException(
            status_code=400, detail="No valid words extracted from policy"
        )

    result = build_crossword(cleaned)

    if not result["words"]:
        raise HTTPException(
            status_code=400, detail="Could not build crossword layout from extracted words"
        )

    return result


@app.post("/api/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    contents = await file.read()
    try:
        reader = PdfReader(io.BytesIO(contents))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {str(e)}")
    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from PDF")
    return {"text": text[:8000]}
