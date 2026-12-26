from fastapi import Depends, FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError
from collections.abc import Iterator
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from auth import current_user
from config import FRONTEND_ORIGIN, MODEL_API_KEY, MODEL_BASE_URL, MODEL_NAME
from db import Base, engine, Script
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer
from sqlalchemy import select

app = FastAPI()
Base.metadata.create_all(engine)


client = OpenAI(base_url=MODEL_BASE_URL, api_key=MODEL_API_KEY)
embedder = SentenceTransformer("all-MiniLM-L6-v2")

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


# The shape the model must reply in for /ideas.
class Idea(BaseModel):
    title: str
    story: str


class IdeaList(BaseModel):
    ideas: list[Idea] = Field(min_length=5, max_length=5)


def ask_model[T: BaseModel](system: str, prompt: str, shape: type[T]) -> T:
    """Ask for a reply in a fixed JSON shape. Swap this for Bedrock later."""
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        max_tokens=1000,
        # vLLM only lets the model write text that fits this JSON schema.
        response_format={
            "type": "json_schema",
            "json_schema": {"name": shape.__name__, "schema": shape.model_json_schema()},
        },
    )
    # Raises ValidationError if the reply was cut off before the JSON was finished.
    return shape.model_validate_json(response.choices[0].message.content or "")


def stream_model(system: str, prompt: str) -> Iterator[str]:
    """The only place that talks to the model. Swap this for Bedrock later."""
    response = client.chat.completions.create(
        model=MODEL_NAME,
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
    allow_origins=[FRONTEND_ORIGIN],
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
        "Give me 5 new, different story ideas. For each one, give a short title "
        "and one sentence saying what happens in the story."
    )
    try:
        reply = ask_model(system, prompt, IdeaList)
    except ValidationError:
        raise HTTPException(status_code=502, detail="The model gave a bad reply. Try again.")

    ideas = [f"{idea.title}: {idea.story}" for idea in reply.ideas]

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