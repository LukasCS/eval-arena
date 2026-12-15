#!/bin/sh
# Load the downloaded GGUF files into an Ollama container named "ollama" with the chat templates in ollama/.
# Usage: sh tools/ollama_create.sh models/
set -e
dir="$1"
for f in ollama/*.Modelfile; do
  name=$(basename "$f" .Modelfile)
  docker cp "$dir/$name.gguf" "ollama:/root/$name.gguf"
  docker cp "$f" "ollama:/root/$name.Modelfile"
  docker exec -w /root ollama ollama create "$name" -f "/root/$name.Modelfile"
done
docker exec ollama ollama list
