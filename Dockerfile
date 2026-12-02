FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=build_ca,target=/run/secrets/build_ca \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi && \
    python -m pip install --no-cache-dir -r requirements.txt
COPY studio studio
COPY static static
COPY templates templates
RUN chmod -R a+rX studio static templates && useradd --system --uid 10001 studio && mkdir data && chown studio data
USER studio
EXPOSE 3000
CMD ["python","-m","uvicorn","studio.app:app","--host","0.0.0.0","--port","3000","--workers","1"]
