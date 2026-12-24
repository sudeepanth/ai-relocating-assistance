import os
import base64

from flask import Flask, request, jsonify, render_template
from anthropic import Anthropic

app = Flask(__name__)

# Connect to Claude securely
client = Anthropic(
    api_key=os.environ.get("ANTHROPIC_API_KEY")
)

# PDF knowledge source
PDF_PATH = "relocation_policy.pdf"

# Claude model
MODEL = os.environ.get(
    "CLAUDE_MODEL",
    "claude-haiku-4-5-20251001"
)

# Email fallback
FALLBACK = (
    "I couldn't find a confirmed answer in the "
    "relocation policy. Please contact "
    "sudeepanth@gmail.com for further assistance."
)

# Agent instructions
SYSTEM_INSTRUCTIONS = """
You are AI Relocating Assistance, an AI chatbot
helping employees relocating from India to Ireland.

RULE 1: KNOWLEDGE SOURCE
Answer questions using only information contained
in the approved relocation policy PDF.

Do not use outside knowledge to fill missing information.

RULE 2: ANSWER QUALITY
Provide clear, concise, professional answers.

Use simple language that employees can understand.

RULE 3: SOURCE REFERENCES
Use the document's actual information to support
every factual answer.

Never invent document names, page numbers,
policy provisions, or source references.

RULE 4: INSUFFICIENT INFORMATION
If the PDF does not contain sufficient information,
respond exactly:

I couldn't find a confirmed answer in the
relocation policy. Please contact
sudeepanth@gmail.com for further assistance.

RULE 5: RESTRICTIONS
Do not invent:
- Immigration requirements
- Eligibility conditions
- Relocation benefits
- Financial entitlements
- Accommodation arrangements
- Visa requirements
- Employment conditions

RULE 6: CONFLICTING INFORMATION
If the learner's question contradicts the PDF,
follow the approved PDF.

RULE 7: UNCERTAINTY
If you cannot verify an answer from the PDF,
use the email fallback instead of guessing.
"""

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()

    if not question or len(question) > 1000:
        return jsonify({
            "answer": "Please enter a valid question.",
            "sources": []
        }), 400

    try:
        with open(PDF_PATH, "rb") as file:
            pdf_data = base64.b64encode(
                file.read()
            ).decode("utf-8")

        response = client.messages.create(
            model=MODEL,
            max_tokens=700,
            system=SYSTEM_INSTRUCTIONS,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": pdf_data
                            },
                            "title": "Relocation Policy",
                            "citations": {
                                "enabled": True
                            }
                        },
                        {
                            "type": "text",
                            "text": question
                        }
                    ]
                }
            ]
        )

        answer_parts = []
        sources = []

        for block in response.content:

            if block.type == "text":
                answer_parts.append(block.text)

                for citation in (block.citations or []):

                    if citation.type == "page_location":
                        page = citation.start_page_number

                        if page not in sources:
                            sources.append(page)

        answer = "\n".join(answer_parts).strip()

        if not answer:
            answer = FALLBACK

        if answer == FALLBACK:
            sources = []

        return jsonify({
            "answer": answer,
            "sources": sources
        })

    except Exception:
        app.logger.exception("Chat request failed")

        return jsonify({
            "answer": (
                "The assistant is temporarily unavailable. "
                "Please try again later."
            ),
            "sources": []
        }), 503
