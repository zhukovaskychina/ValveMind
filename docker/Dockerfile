FROM opencfd/openfoam-run:2312

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip libgl1 libglu1-mesa \
        libxrender1 libxext6 libsm6 libice6 libxcursor1 libxft2 libfontconfig1 libxinerama1 \
    && rm -rf /var/lib/apt/lists/*
RUN ln -s /usr/bin/python3 /usr/local/bin/python

WORKDIR /workspace
COPY pyproject.toml ./
COPY app ./app
COPY data ./data
COPY scripts ./scripts
RUN python3 -m pip install --no-cache-dir \
    fastapi "uvicorn[standard]" pydantic python-multipart pyyaml numpy matplotlib \
    meshio gmsh httpx pymupdf pillow pytest langgraph langgraph-checkpoint-sqlite \
    langchain-core langchain-openai

COPY docker/openfoam_env.sh /usr/local/bin/openfoam-env
RUN chmod +x /usr/local/bin/openfoam-env

EXPOSE 8000
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000"]
