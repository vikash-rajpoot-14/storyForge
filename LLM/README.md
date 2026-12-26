# LLM server

Runs the local model for StoryForge with vLLM (vllm-metal on Apple Silicon).

## Start the server

source .venv-vllm/bin/activate.fish
vllm serve Qwen/Qwen2.5-0.5B-Instruct

It runs on port 8000. Leave this terminal open while the backend is running.