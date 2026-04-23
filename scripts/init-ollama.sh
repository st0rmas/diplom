#!/bin/sh
set -eu

export OLLAMA_HOST="${OLLAMA_URL:-http://ollama:11434}"
GENERATION_MODEL="${GENERATION_MODEL:-qwen3:8b}"
PLANNER_PROVIDER="${PLANNER_PROVIDER:-ollama}"
PLANNER_MODEL="${PLANNER_MODEL:-${GENERATION_MODEL}}"
ANSWER_PROVIDER="${ANSWER_PROVIDER:-ollama}"
ANSWER_MODEL="${ANSWER_MODEL:-${GENERATION_MODEL}}"
EMBEDDING_PROVIDER="${EMBEDDING_PROVIDER:-ollama}"
EMBEDDING_MODEL="${EMBEDDING_MODEL:-nomic-embed-text}"

echo "Waiting for Ollama at ${OLLAMA_HOST}..."
until ollama list >/dev/null 2>&1; do
  sleep 2
done

if [ "${PLANNER_PROVIDER}" = "ollama" ]; then
  echo "Pulling planner model: ${PLANNER_MODEL}"
  ollama pull "${PLANNER_MODEL}"
fi

if [ "${ANSWER_PROVIDER}" = "ollama" ] && [ "${ANSWER_MODEL}" != "${PLANNER_MODEL}" -o "${ANSWER_PROVIDER}" != "${PLANNER_PROVIDER}" ]; then
  echo "Pulling answer model: ${ANSWER_MODEL}"
  ollama pull "${ANSWER_MODEL}"
fi

if [ "${EMBEDDING_PROVIDER}" = "ollama" ]; then
  echo "Pulling embedding model: ${EMBEDDING_MODEL}"
  ollama pull "${EMBEDDING_MODEL}"
fi

echo "Ollama models are ready."
