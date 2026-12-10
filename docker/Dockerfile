FROM opencfd/openfoam-default:2312

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY pyproject.toml ./
COPY app ./app
COPY data ./data
RUN python3 -m pip install --no-cache-dir -e .

COPY docker/openfoam_env.sh /usr/local/bin/openfoam-env
RUN chmod +x /usr/local/bin/openfoam-env

EXPOSE 8000
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000"]
