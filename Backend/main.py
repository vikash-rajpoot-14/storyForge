from fastapi import Depends, FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel
from collections.abc import Iterator
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import re
from auth import current_user
from db import Base, engine, Script
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer
from sqlalchemy import select

app = FastAPI()
Base.metadata.create_all(engine)


client = OpenAI(base_url="http://localhost:8000/v1", api_key="local")
embedder = SentenceTransformer("all-MiniLM-L6-v2")

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"

# What each channel is about. This moves to Postgres later.
CHANNELS = {
    "Manhwa Verse": "Korean webtoon-style stories with action, fantasy and strong heroes.",
    "Dharma Tales": "Stories from Hindu mythology, told simply, each with a moral.",
    "Small Stories": "Short, gentle, emotional animated stories about ordinary people.",
}


class IdeaRequest(BaseModel):
    channel: str

class ScriptRequest(BaseModel):
    channel:str
    idea:str


def ask_model(system: str, prompt: str) -> str:
    """The only place that talks to the model. Swap this for Bedrock later."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        max_tokens=400,
    )
    return response.choices[0].message.content


def stream_model(system: str, prompt: str) -> Iterator[str]:
    """The only place that talks to the model. Swap this for Bedrock later."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        max_tokens=1000,
        stream=True
    )
    for chunk in response:
         text = chunk.choices[0].delta.content
         if text:
              yield text
         

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def is_repeat(channel, idea, session):
    vec = embedder.encode(idea).tolist()
    distance = session.scalar(
        select(Script.embedding.cosine_distance(vec))
        .where(Script.channel == channel)
        .order_by(Script.embedding.cosine_distance(vec))
        .limit(1)
    )

    print(idea, distance)
    return distance is not None and distance < 0.2

@app.post("/ideas", dependencies=[Depends(current_user)])
def get_ideas(request: IdeaRequest):
    description = CHANNELS.get(request.channel)
    if description is None:
        raise HTTPException(status_code=404, detail="Unknown channel")

    system = f"You suggest story ideas for a YouTube channel. About the channel: {description}"
    prompt = (
        "Give me 5 new story ideas as a numbered list. "
        "Put each idea on one line, like this:\n"
        "1. Title: one sentence about the story"
    )
    text = ask_model(system, prompt)

    # Keep only the numbered lines, without the number
    ideas = re.findall(r"^\s*\d+[.)]\s*(.+)$", text, flags=re.MULTILINE)

    with Session(engine) as session:
        ideas = [i for i in ideas if not is_repeat(request.channel, i, session)]

    return {"ideas": ideas}

@app.post("/script", dependencies=[Depends(current_user)])
def get_script(request:ScriptRequest):
    description = CHANNELS.get(request.channel)
    if description is None:
             raise HTTPException(status_code=404, detail="Unknown channel")
    system = (
        "You write narration scripts for a YouTube channel. "
        f"About the channel: {description}"
    )
    prompt = (
        f"Write a short video script for this story idea: {request.idea}\n"
        "Start with a strong opening line that hooks the viewer. "
        "Then tell the story in order and finish with a clear ending. "
        "Keep it under 500 words. "
        "Write only the words the narrator says, with no headings or notes."
    )
    def generate():
        parts = []
        for text in stream_model(system, prompt):
            parts.append(text)
            yield text
        with Session(engine) as session:
            session.add(Script(
                channel=request.channel,
                idea=request.idea,
                content="".join(parts),
                embedding=embedder.encode(request.idea).tolist(),
            ))
            session.commit()

    return StreamingResponse(generate(), media_type="text/plain")