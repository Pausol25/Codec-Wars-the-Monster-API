# Dockerfile - recipe to build the image that runs the API.
# Each instruction creates a cached "layer"; Docker reuses a layer
# if nothing it depends on has changed since the last build.

# 1. Base image: Debian Linux with Python 3.12 already installed.
#    "slim" leaves out compilers and docs, so the image is much smaller.
FROM python:3.12-slim

# 2. Folder inside the container where the next commands run
#    (created automatically if it does not exist).
WORKDIR /code

# 3. Copy ONLY requirements.txt first. It rarely changes, so Docker
#    can reuse the cached install step below when you only edit code.
COPY requirements.txt .

# 4. Install the dependencies. --no-cache-dir stops pip from keeping
#    downloaded files, which would only make the image bigger.
RUN pip install --no-cache-dir -r requirements.txt

# 5. Now copy the application code (changes often, so it goes last).
#    app/ has the HTTP routes and services/ the image/JPEG logic they call.
#    tests/, screenshots/ and the rest are not needed to run the API.
COPY services/ ./services/
COPY app/ ./app/


# Run the API as a non-root user.
RUN useradd --uid 10001 --create-home appuser \
    && mkdir -p /data \
    && chown appuser:appuser /data

USER appuser

# 6. Document that the app listens on port 8000. This does not publish
#    the port by itself; `docker run -p` does that.
EXPOSE 8000

# 7. Command run when the container starts. `fastapi run` starts Uvicorn
#    in production mode, listening on 0.0.0.0 (all interfaces), which is
#    needed so the host can reach it from outside the container.
#    Exec form (a JSON list) lets the server receive Ctrl+C / docker stop.
CMD ["fastapi", "run", "app/main.py", "--port", "8000"]
