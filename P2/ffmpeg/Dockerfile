# Dockerfile - a container whose only job is running FFmpeg.
# Two ways to use it:
#   - by hand:  docker run --rm <image> <ffmpeg arguments>
#               e.g. docker run --rm ffmpeg-p1 -version
#   - as the API's worker: compose.yaml starts watcher.py instead, which runs
#     the ffmpeg jobs the API leaves in the shared /data volume.

# 1. Base image: Alpine Linux, a minimal distribution (~8 MB) that keeps
#    the final image much smaller than a Debian/Ubuntu-based one.
#    The version is pinned so every build gets the same packages.
FROM alpine:3.22

# 2. python3 is only for watcher.py, the small job runner.
#    --no-cache downloads the package index on the fly and does not keep
#    it inside the image, so no extra megabytes are left behind.
RUN apk add --no-cache python3

#    FFmpeg itself is copied from an image with static binaries (they need no
#    libraries). Alpine's own package (6.1) is compiled without libvmaf, the
#    quality metric of P2 exercise 3. https://github.com/wader/static-ffmpeg
COPY --from=mwader/static-ffmpeg:9.1-1 /ffmpeg /ffprobe /usr/local/bin/

# 3. The job watcher script (compose.yaml runs it; `docker run` does not).
COPY watcher.py /app/watcher.py

# 4. Folder inside the container where FFmpeg works. Mount your files here
#    with `-v` (or the shared volume in compose) so FFmpeg can read inputs
#    and write outputs.
WORKDIR /data

# Run FFmpeg and the watcher as a non-root user.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -u 10001 -G appgroup appuser \
    && mkdir -p /data \
    && chown appuser:appgroup /data

USER appuser


# 5. ENTRYPOINT turns the container into the `ffmpeg` command itself:
#    whatever you write after the image name in `docker run` is passed
#    to ffmpeg as arguments. Exec form (a JSON list) means no shell in
#    between, so Ctrl+C / docker stop reach FFmpeg directly.
ENTRYPOINT ["ffmpeg"]

# 6. Default arguments when none are given: just print the version.
#    Any arguments you pass to `docker run` replace this.
CMD ["-version"]
