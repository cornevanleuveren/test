# The demo Aspected for the Replit page: the official image with the embedding model baked in
# (same as aspected-use-cases/samebutbetter/deploy/aspected.Dockerfile). The index lives on the disk
# at /app/data; the model (274 MB, read only) travels in the image and is checked against its SHA-256.
FROM xillio/aspected:latest

ARG MODEL=nomic-embed-text-v1.5.f16.gguf
ARG MODEL_SHA=f7af6f66802f4df86eda10fe9bbcfc75c39562bed48ef6ace719a251cf1c2fdb
RUN mkdir -p /app/models \
 && wget -q -O /app/models/$MODEL "https://huggingface.co/nomic-ai/nomic-embed-text-v1.5-GGUF/resolve/main/$MODEL" \
 && echo "$MODEL_SHA  /app/models/$MODEL" | sha256sum -c -

EXPOSE 8080
