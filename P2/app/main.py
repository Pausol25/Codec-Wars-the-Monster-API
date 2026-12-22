# main.py - entry point of the "JPEG as a Service" API.
#
# FastAPI reads the Python type hints and decorators below to build the
# HTTP routes, validate inputs, and generate the interactive docs at /docs.
# The routes only handle HTTP (inputs, errors, responses): all the image
# and compression logic lives in services/.

import math
import os
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from PIL import Image

from app.schemas import RGB, YUV, ChromaMode, FFmpegJPEGResult, JPEGResult
from services import ffmpeg, images
from services.chroma import ChromaSubsampler
from services.color import ColorTranslator
from services.mini_jpeg import MiniJPEG

from app.schemas import BattleResult, JobStatus, VideoGOP, VideoInfo, VideoTracks
from services import battle, codec_wars, jobs, ladder, quality, streaming, transcode


@asynccontextmanager
async def lifespan(app):
    jobs.clean()  # files of a previous run: nobody can ask for them any more
    yield


# The application object. Uvicorn (the web server that `fastapi run` starts)
# looks for this variable to know what to serve. The title shows up in /docs.
app = FastAPI(title="Monster API", lifespan=lifespan)

# CORS: lets a player on another website (another "origin") read the HLS streams.
# Any origin, because the API has no logins or cookies that another site could use.
# Only reading: GET, and Range, which some players use to ask for a part of a file.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"],
                   allow_headers=["Range"], expose_headers=["Content-Length", "Content-Range"])

# Largest width/height accepted by /image/resize, so one request
# cannot ask for a huge image and use up the server's memory.
MAX_SIDE = 8000

# Tells /docs that these routes answer with a PNG image, not JSON.
PNG_RESPONSE = {200: {"content": {"image/png": {}}, "description": "The processed image, as PNG."}}



MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MiB


def read_upload(file: UploadFile) -> Image.Image:
    # Read at most 20 MiB + 1 byte to detect oversized uploads.
    data = file.file.read(MAX_UPLOAD_BYTES + 1)

    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Image file is too large (maximum 20 MiB)",
        )

    try:
        return images.open_image(data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))



def png_response(image: Image.Image) -> Response:
    return Response(content=images.to_png(image), media_type="image/png")


def no_infinity(psnr: float) -> float | None:
    # JSON has no "infinity": an identical image (PSNR = inf) is sent as null
    return None if math.isinf(psnr) else psnr


def call_ffmpeg(job, *args):
    # Runs a services.ffmpeg function and turns its errors into HTTP answers:
    # 504 if the FFmpeg container did not answer in time, 502 if FFmpeg failed.
    try:
        return job(*args)
    except ffmpeg.FFmpegTimeout as error:
        raise HTTPException(status_code=504, detail=str(error))
    except ffmpeg.FFmpegError as error:
        raise HTTPException(status_code=502, detail=str(error))


# @app.get("/health") registers the function below as the handler for
# HTTP GET requests to the path /health.
@app.get("/health", tags=["status"])
def health() -> dict[str, str]:
    """Liveness check: if this answers, the server is up."""
    # FastAPI converts the returned dict to JSON automatically,
    # so the client receives: {"status": "ok"} with HTTP 200.
    return {"status": "ok"}


# The routes are plain `def`, not `async def`: the work is CPU-heavy, and
# FastAPI runs plain functions in a thread pool so the server stays responsive.

@app.post("/color/rgb-to-yuv", tags=["color"], summary="Convert an RGB colour to YUV")
def rgb_to_yuv(color: RGB) -> YUV:
    """Converts one RGB colour (each channel 0-255) to YUV with the BT.601
    coefficients. Values outside 0-255 are rejected with a 422 error."""
    y, u, v = ColorTranslator().rgb_to_yuv(color.r, color.g, color.b)
    return YUV(y=y, u=u, v=v)


@app.post("/image/resize", tags=["image"], summary="Resize an image",
          response_class=Response, responses=PNG_RESPONSE)
def resize_image(
    file: Annotated[UploadFile, File(description="Image to resize (PNG, JPEG, ...)")],
    width: Annotated[int, Form(gt=0, le=MAX_SIDE, description="New width in pixels")],
    height: Annotated[int, Form(gt=0, le=MAX_SIDE, description="New height in pixels")],
):
    """Resizes the uploaded image to exactly `width` x `height` pixels with
    bicubic interpolation and returns it as PNG. The aspect ratio is not kept."""
    image = read_upload(file)
    return png_response(images.resize(image, width, height))


@app.post("/image/chroma", tags=["image"], summary="Apply chroma subsampling",
          response_class=Response, responses=PNG_RESPONSE)
def chroma_subsampling(
    file: Annotated[UploadFile, File(description="Image to process")],
    mode: Annotated[ChromaMode, Form(description="4:4:4 keeps all colour, 4:2:2 halves it horizontally, 4:2:0 in both directions")],
):
    """Converts the image to YUV, keeps the luma (Y) intact and averages the
    chroma (U, V) over groups of pixels according to `mode`, then returns
    the result as PNG so you can see the colour detail that is lost."""
    image = read_upload(file)
    rgb = np.array(images.to_rgb(image))
    result = ChromaSubsampler().apply(rgb, mode.value)
    return png_response(Image.fromarray(result))


@app.post("/jpeg/encode", tags=["jpeg"], summary="Compress an image with Mini-JPEG")
def jpeg_encode(
    file: Annotated[UploadFile, File(description="Image to compress (converted to grayscale)")],
    quality: Annotated[int, Form(ge=1, le=100, description="JPEG quality, 1 (smallest) to 100 (best)")],
) -> JPEGResult:
    """Runs the Mini-JPEG from Seminar 1 on the grayscale image (8x8 blocks,
    DCT, quantization, zigzag, RLE), decodes it back and returns the
    compressed size in RLE pairs and the PSNR against the original.
    Large images take a few seconds: every block is processed in Python."""
    image = read_upload(file)
    jpeg = MiniJPEG()
    result = jpeg.evaluate(jpeg.to_grayscale(image), quality)
    result["psnr_db"] = no_infinity(result["psnr_db"])
    return JPEGResult(**result)


# --- FFmpeg endpoints: the work runs in the FFmpeg container ----------------

FFMPEG_ERRORS = {
    502: {"description": "FFmpeg failed to process the image."},
    504: {"description": "The FFmpeg container did not answer in time (is it running?)."},
}


@app.post("/ffmpeg/resize", tags=["ffmpeg"], summary="Resize an image with FFmpeg",
          response_class=Response, responses={**PNG_RESPONSE, **FFMPEG_ERRORS})
def ffmpeg_resize(
    file: Annotated[UploadFile, File(description="Image to resize (PNG, JPEG, ...)")],
    width: Annotated[int, Form(gt=0, le=MAX_SIDE, description="New width in pixels")],
    height: Annotated[int, Form(gt=0, le=MAX_SIDE, description="New height in pixels")],
):
    """Same as /image/resize, but done by FFmpeg's scale filter (bicubic) in
    the FFmpeg container, like S1 exercise 4. Returns the image as PNG."""
    image = read_upload(file)
    png = call_ffmpeg(ffmpeg.resize, image, width, height)
    return Response(content=png, media_type="image/png")


@app.post("/ffmpeg/jpeg", tags=["ffmpeg"], summary="Compress an image with FFmpeg's JPEG encoder",
          responses=FFMPEG_ERRORS)
def ffmpeg_jpeg(
    file: Annotated[UploadFile, File(description="Image to compress")],
    quality: Annotated[int, Form(ge=2, le=31, description="FFmpeg -q:v: 2 (best quality) to 31 (smallest file)")],
    gray: Annotated[bool, Form(description="Convert to grayscale first, like the S1 comparison with Mini-JPEG")] = False,
) -> FFmpegJPEGResult:
    """Encodes the image as a real JPEG file with FFmpeg (in the FFmpeg
    container) and returns its size in bytes and the PSNR of the decoded
    JPEG against the original, to compare with /jpeg/encode (S1 exercise 8)."""
    image = read_upload(file)
    result = call_ffmpeg(ffmpeg.jpeg_report, image, quality, gray)
    result["psnr_db"] = no_infinity(result["psnr_db"])
    return FFmpegJPEGResult(**result)

#EXERCISE 5

@app.post("/battle", tags=["jpeg"], summary="Compare JPEG and JPEG2000")
def compare_codecs(
    file: Annotated[UploadFile, File(...)],
    target_size: Annotated[
    int, Form(ge=1000, le=10_000_000, description="Target file size in bytes")
],
) -> BattleResult:
    image = read_upload(file)

    if min(image.size) < 3:
        raise HTTPException(
            status_code=400,
            detail="Image must be at least 3x3 pixels",
        )

    result = call_ffmpeg(battle.battle, image, target_size)
    return BattleResult(**result)

def call_video_job(file: UploadFile, job, *args):
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Video file is too large (maximum 20 MiB)")
    if not data:
        raise HTTPException(400, "Empty video file")
    try:
        return call_ffmpeg(job, data, *args)
    except ffmpeg.InvalidVideo as error:
        raise HTTPException(400, str(error)) from error


@app.post("/video/info", response_model=VideoInfo)
def video_info(file: UploadFile):
    """Inspect the first video stream. Unavailable properties are null."""
    return call_video_job(file, ffmpeg.video_info)


@app.post("/video/resize", response_class=Response, responses={
    200: {"content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
    **FFMPEG_ERRORS,
})
def video_resize(
    file: UploadFile,
    width: Annotated[int, Form(gt=0, le=MAX_SIDE)],
    height: Annotated[int, Form(gt=0, le=MAX_SIDE)],
):
    """Scale the video to the exact dimensions in pixels and keep optional audio."""
    mp4 = call_video_job(file, ffmpeg.resize_video, width, height)
    return Response(content=mp4, media_type="video/mp4",
                    headers={"Content-Disposition": 'attachment; filename="resized.mp4"'})


@app.post("/video/chroma", response_class=Response, responses={
    200: {"content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
    **FFMPEG_ERRORS,
})
def video_chroma(
    file: UploadFile,
    subsampling: Annotated[Literal["4:4:4", "4:2:2", "4:2:0"], Form()],
):
    """Convert chroma subsampling, padding odd dimensions to the next even size."""
    mp4 = call_video_job(file, ffmpeg.convert_chroma, subsampling)
    return Response(content=mp4, media_type="video/mp4",
                    headers={"Content-Disposition": 'attachment; filename="chroma.mp4"'})


@app.post("/video/multitrack", response_class=Response, responses={
    200: {"content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
    **FFMPEG_ERRORS,
})
def video_multitrack(file: UploadFile):
    """Return the first 20 seconds with mono AAC, lower-rate stereo MP3 and stereo AC-3."""
    mp4 = call_video_job(file, ffmpeg.multitrack_video)
    return Response(content=mp4, media_type="video/mp4",
                    headers={"Content-Disposition": 'attachment; filename="multitrack.mp4"'})


@app.post("/video/tracks", response_model=VideoTracks)
def video_tracks(file: UploadFile):
    """List all streams and count video, audio and subtitle tracks."""
    return call_video_job(file, ffmpeg.video_tracks)


@app.post("/video/motion-vectors", response_class=Response, responses={
    200: {"content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
    **FFMPEG_ERRORS,
})
def video_motion_vectors(file: UploadFile):
    """Overlay decoder-exported motion vectors from P and B frames."""
    mp4 = call_video_job(file, ffmpeg.motion_vectors)
    return Response(content=mp4, media_type="video/mp4",
                    headers={"Content-Disposition": 'attachment; filename="motion-vectors.mp4"'})


@app.post("/video/yuv-histogram", response_class=Response, responses={
    200: {"content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
    **FFMPEG_ERRORS,
})
def video_yuv_histogram(file: UploadFile):
    """Show stacked Y, U and V histograms for each video frame."""
    mp4 = call_video_job(file, ffmpeg.yuv_histogram)
    return Response(content=mp4, media_type="video/mp4",
                    headers={"Content-Disposition": 'attachment; filename="yuv-histogram.mp4"'})


@app.post("/video/gop", response_model=VideoGOP)
def video_gop(file: UploadFile):
    """Report frame types and encoded packet sizes in presentation order."""
    return call_video_job(file, ffmpeg.video_gop)


# --- Transcoding: long jobs that run in the background -----------------------

MAX_TRANSCODE_BYTES = 200 * 1024 * 1024  # 200 MiB
RESULT_TYPES = {"mp4": "video/mp4", "webm": "video/webm", "json": "application/json"}
job_queue = jobs.JobQueue()


def save_upload(file: UploadFile, path: str):
    # In pieces, so a big video is never whole in memory
    size = 0
    with open(path, "wb") as target:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_TRANSCODE_BYTES:
                raise HTTPException(413, "Video file is too large (maximum 200 MiB)")
            target.write(chunk)
    if not size:
        raise HTTPException(400, "Empty video file")


def start_transcode(file: UploadFile, task, *args) -> JobStatus:
    """Save and check the upload now, and leave the encoding for later."""
    return start_job({"input": file}, task, *args)


def start_job(uploads: dict[str, UploadFile], task, *args) -> JobStatus:
    """Save and check each upload as the file with its name, and queue the task.

    The task gets the video_info() of each upload after `args`. With more than one
    upload, a 400 says which one is wrong.
    """
    job = job_queue.create()
    infos = []
    try:
        for name, file in uploads.items():
            try:
                save_upload(file, os.path.join(job.folder, name))
                infos.append(call_ffmpeg(ffmpeg.video_info, None,
                                         transcode.shared_path(job.id, name)))
            except ffmpeg.InvalidVideo as error:
                raise HTTPException(400, str(error)) from error
    except HTTPException as error:
        job_queue.discard(job)
        if error.status_code == 400 and len(uploads) > 1:
            error.detail = f"{name}: {error.detail}"
        raise
    except Exception:
        job_queue.discard(job)
        raise
    job_queue.start(job, task, *args, *infos)
    return job_status(job.id)


def find_job(job_id: str) -> jobs.Job:
    job = job_queue.get(job_id)
    if job is None:
        raise HTTPException(404, "Unknown job (it may have expired)")
    return job


@app.post("/video/convert", status_code=202, tags=["transcoding"],
          summary="Convert a video to VP8, VP9, H.265 or AV1", responses=FFMPEG_ERRORS)
def video_convert(
    file: Annotated[UploadFile, File(description="Any video that FFmpeg can read, up to 200 MiB")],
    codec: Annotated[Literal["vp8", "vp9", "h265", "av1"], Form()],
    bitrate_kbps: Annotated[int, Form(ge=100, le=20000, description="Target video bitrate")] = 2000,
) -> JobStatus:
    """Starts the conversion and answers at once. Follow it in `GET /jobs/{id}`.
    VP8 and VP9 give a WebM file with Opus audio; H.265 and AV1, an MP4 with AAC."""
    return start_transcode(file, transcode.convert, codec, bitrate_kbps)


@app.post("/video/codec-wars", status_code=202, tags=["transcoding"],
          summary="Compare VP8, VP9, H.265 and AV1 at the same bitrate", responses=FFMPEG_ERRORS)
def video_codec_wars(
    file: Annotated[UploadFile, File(description="Video to encode, up to 200 MiB")],
    bitrate_kbps: Annotated[int, Form(ge=100, le=20000)] = 1000,
    seconds: Annotated[int, Form(ge=1, le=60, description="Use only the start of the video")] = 20,
    runs: Annotated[int, Form(ge=1, le=5, description="Times each encode is repeated")] = 1,
) -> JobStatus:
    """Encodes the video with the four codecs and measures time, size and VMAF.
    It takes minutes. The result of the job is a JSON file."""
    return start_transcode(file, codec_wars.benchmark, bitrate_kbps, seconds, runs)


@app.post("/video/ladder", status_code=202, tags=["transcoding"],
          summary="Generate an encoding ladder", responses=FFMPEG_ERRORS)
def video_ladder(
    file: Annotated[UploadFile, File(description="Video to encode, up to 200 MiB")],
    hls: Annotated[bool, Form(description="Also package it as HLS for a player")] = False,
) -> JobStatus:
    """Encodes the video in H.264 at 1080p, 720p, 480p and 360p (5000, 2800, 1400 and
    800 kb/s), skipping the sizes bigger than the original. The result of the job is the
    list of renditions; download each one from `GET /jobs/{id}/files/{name}`.

    With `hls`, the renditions are also cut into segments of 2 s, and `stream_url` gives
    the master playlist to open in a player."""
    return start_transcode(file, streaming.create_hls_ladder if hls else ladder.create_ladder)


@app.post("/video/vmaf", status_code=202, tags=["quality"],
          summary="Compare two videos with VMAF, PSNR and SSIM", responses=FFMPEG_ERRORS)
def video_vmaf(
    reference: Annotated[UploadFile, File(description="The original video, up to 200 MiB")],
    distorted: Annotated[UploadFile, File(description="The encoded video, up to 200 MiB")],
    seconds: Annotated[int | None, Form(ge=1, le=60,
                                        description="Compare only the start")] = None,
) -> JobStatus:
    """Measures how similar `distorted` is to `reference`. The result of the job is a JSON
    file with `vmaf` (mean over frames), `vmaf_min` (worst frame), `psnr` and `ssim`.

    Both videos are compared at the size and frame rate of the reference, up to the end of
    the shorter one. A smaller `distorted`, like a rung of the ladder, is scaled up first
    (bicubic), and `scaled` is true."""
    return start_job({"reference": reference, "distorted": distorted},
                     quality.measure, seconds)


@app.get("/jobs/{job_id}", tags=["transcoding"], summary="Progress of a job")
def job_status(job_id: str) -> JobStatus:
    job = find_job(job_id)
    done = job.status == "done"
    return JobStatus(
        id=job.id, status=job.status, step=job.step, progress=job.progress,
        error=job.error, seconds=job.seconds,
        size_bytes=os.path.getsize(os.path.join(job.folder, job.file)) if done else None,
        result_url=f"/jobs/{job.id}/result" if done else None,
        stream_url=f"/streams/{job.id}/{streaming.MASTER}" if done and has_stream(job) else None,
    )


def has_stream(job):
    return os.path.isfile(os.path.join(job.folder, streaming.FOLDER, streaming.MASTER))


@app.get("/jobs/{job_id}/result", response_class=FileResponse, tags=["transcoding"],
         summary="Result of a job: a video, or a JSON for codec-wars and ladder")
def job_result(job_id: str):
    return job_file(job_id, find_job(job_id).file)


@app.get("/jobs/{job_id}/files/{name}", response_class=FileResponse, tags=["transcoding"],
         summary="Download one file of a job, like a rendition of a ladder")
def job_file(job_id: str, name: str):
    job = find_job(job_id)
    if job.status != "done":
        raise HTTPException(409, f"The job has no result: its status is {job.status}")
    # Only names that are in the folder of the job, never a path built by the client
    media_type = RESULT_TYPES.get(name.rpartition(".")[2])
    if media_type is None or name not in os.listdir(job.folder):
        raise HTTPException(404, "The job has no file with that name")
    return FileResponse(os.path.join(job.folder, name), filename=name, media_type=media_type,
                        content_disposition_type="inline")  # so browsers can play it


PLAYER = os.path.join(os.path.dirname(__file__), "static", "player.html")


@app.get("/player", response_class=FileResponse, tags=["streaming"],
         summary="Web player for the HLS streams")
def player():
    """Open `/player?job={id}` in a browser to watch the stream of a ladder made with `hls`.
    It shows the rendition that is playing, and the player changes it when the network
    changes. The quality can also be chosen by hand."""
    return FileResponse(PLAYER, media_type="text/html")


# Each extension with the MIME type that players expect: an HLS player does not
# accept a playlist sent as text/plain or a segment as application/octet-stream
STREAM_TYPES = {"m3u8": "application/vnd.apple.mpegurl", "ts": "video/mp2t"}


@app.get("/streams/{job_id}/{path:path}", response_class=FileResponse, tags=["streaming"],
         summary="HLS stream of a ladder: master.m3u8, the playlists and the segments")
def stream_file(job_id: str, path: str):
    """Open `/streams/{id}/master.m3u8` in an HLS player. The playlists point to the
    other files with relative paths, like `720p/index.m3u8`, so the player finds them."""
    job = find_job(job_id)
    folder = os.path.realpath(os.path.join(job.folder, streaming.FOLDER))
    target = os.path.realpath(os.path.join(folder, path))
    media_type = STREAM_TYPES.get(path.rpartition(".")[2])
    # Only files inside the hls folder: the path comes from the client, and "../input"
    # would be the uploaded video
    if (job.status != "done" or media_type is None
            or not target.startswith(folder + os.sep) or not os.path.isfile(target)):
        raise HTTPException(404, "The job has no stream file with that name")
    return FileResponse(target, media_type=media_type)
