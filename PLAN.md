# StoryForge: project plan and handoff

Read this first, then read the code. The code is the truth; this file was written from a
conversation, not by reading the repo. If they disagree, trust the code and update this file.

## What this is

A web app that suggests YouTube story ideas for a chosen channel, then writes a narration
script for the idea the user picks, streamed onto the page.

The owner is a Python backend developer moving into AI engineering. This is a portfolio
project, so it should end up as a real, deployed app, and he should be able to explain every
part of it in an interview.

## How to work with me

- One step or one command at a time. Wait for me to say it's done.
- I'm learning, so explain what new code does and why, briefly and in plain words.
- I often write the code myself. When I ask for code, give me the complete block.
- I don't want surprise costs. Tell me before any step that could charge my AWS account.
- My shell is fish (activate environments with `activate.fish`). I use uv for Python.
- My machine is a Mac M4 with 16 GB of memory.

## Architecture

React page (5173) -> FastAPI (8001) -> vLLM (8000)
                                    -> Postgres with pgvector (5433)
React page -> AWS Cognito, for login

| Part | Choice |
|---|---|
| Frontend | React with Vite, plain JavaScript |
| Backend | FastAPI, SQLAlchemy, psycopg |
| Model, local | vLLM (vllm-metal) running Qwen/Qwen2.5-0.5B-Instruct |
| Model, production | Claude on AWS Bedrock (planned) |
| Embeddings | sentence-transformers, all-MiniLM-L6-v2, 384 numbers |
| Database | Postgres 17 with pgvector, in Docker |
| Login | AWS Cognito user pool, single-page app client, email sign-in |

## Folders

- `backend/`: `main.py` (routes, model calls, repeat check), `db.py` (engine, `Script` table)
- `frontend/`: `src/main.jsx` (AuthProvider and Cognito config), `src/App.jsx` (the page)
- `llm/`: README and the vLLM environment, `.venv-vllm`, which git ignores

## Running it

Docker Desktop must be open. The first three each need their own terminal or stay running.

1. Database: `docker start storyforge-db`
2. Model, in `llm/`: `source .venv-vllm/bin/activate.fish`, then
   `vllm serve Qwen/Qwen2.5-0.5B-Instruct`
3. Backend, in `backend/`: `uv run uvicorn main:app --reload --port 8001`
4. Frontend, in `frontend/`: `npm run dev`, then open http://localhost:5173 (http, not https)

If the database container is ever deleted, recreate it. The data is in the volume:

    docker run -d --name storyforge-db -e POSTGRES_USER=storyforge -e POSTGRES_PASSWORD=localdev -e POSTGRES_DB=storyforge -p 127.0.0.1:5433:5432 -v storyforge-data:/var/lib/postgresql/data pgvector/pgvector:pg17

The password is for local development only. Port 5433 is used because 5432 was already taken.

## How it works

**POST /ideas** `{"channel"}` returns `{"ideas": [...]}`
1. Looks up the channel's description in the `CHANNELS` dictionary. Unknown channel: 404.
2. Asks the model for 5 ideas as a numbered list and pulls out the numbered lines with a regex.
3. Drops ideas too close to a saved one on the same channel (`is_repeat`, cosine distance < 0.2).

**POST /script** `{"channel", "idea"}` streams plain text
1. `stream_model` yields text as the model produces it.
2. `generate` passes each piece to the browser and keeps a copy.
3. When the stream finishes, it saves one `Script` row: channel, idea, content, embedding.
   If the stream fails or the user leaves, nothing is saved.

## Decisions, and why

- Only the channel description goes in the prompt. Given the name, the small model thought
  "Manhwa" was a girl.
- We embed the idea, not the script, because new ideas are compared with old ideas.
- Ideas aren't streamed, because the full text is needed to split it into a list.
- No LangChain for now, to learn what happens underneath.
- vLLM locally because it's free. The backend calls it through the `openai` package.
- Model calls live only in `ask_model` and `stream_model`, so moving to Bedrock changes little.

## Status

Working:
- [x] Ideas, streamed scripts, channel dropdown
- [x] Scripts saved to Postgres with embeddings
- [x] Repeat check runs (it hasn't been seen catching a real repeat yet; distances were 0.4 to 0.5)
- [x] Code pushed to GitHub
- [x] Cognito user pool made, and a test account signs in on the hosted page

In progress:
- [ ] Login in React. `react-oidc-context` is installed and `main.jsx` has the AuthProvider.
      A combined `App.jsx` (StoryForge page plus sign in and sign out) was provided but not yet
      confirmed working. Don't use Amazon's sample `App.js`: it replaces the app and prints
      the login tokens on the page.

## Next steps, in order

1. **Finish React login.** Sign in should return to the page with the email showing. If a
   refresh after login gives an error, clear the `?code=` part of the URL with
   `onSigninCallback` in the AuthProvider config.
2. **Check the login in the backend.** Send the access token as `Authorization: Bearer ...`.
   FastAPI verifies the signature against the user pool's JWKS, plus issuer, expiry,
   `token_use` and `client_id`. Until this is done, the API is open to anyone who can reach it.
3. **Give scripts an owner.** Add the Cognito `sub` to `Script`, and filter by it everywhere,
   including the repeat check.
4. **Saved scripts page.** List and reopen old scripts.
5. **Channel profiles in Postgres** instead of the `CHANNELS` dictionary, editable in the app.
6. **Titles, descriptions and upload-rule checks** for each script.
7. **Token budget per user.** Reserve the worst case before the call, cap with `max_tokens`,
   then charge what was really used. Redis was the idea for this.
8. **Evals and tracking.** Score script quality, and log tokens, cost and response time.
9. **Styling.** Vite's default `index.css` import was removed, so the page is plain.
10. **Move to Bedrock.** This costs money per call, and the account has no credits.
11. **Deploy.** A container on a simple service rather than EKS. Choose it when we get there.

## Known gaps

- `create_all` doesn't change existing tables. After a model change, either drop the local
  table or, better, add Alembic before there is data worth keeping.
- The small model sometimes ignores the numbered format, so there may be fewer than 5 ideas or none.
- Ideas that were shown but not used aren't saved, so they can come back.
- Sign out only clears the login in the page. Cognito still remembers the session.
- The database URL, API address and allowed origin are written in the code. Move them to
  environment variables before deploying.
- The channel descriptions were guesses. The owner should correct them.
