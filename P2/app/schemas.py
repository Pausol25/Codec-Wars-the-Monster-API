# schemas.py - shapes of the JSON the API receives and returns.
# Pydantic validates incoming data against these classes (a value out of
# range gives a 422 error automatically) and /docs shows them as examples.

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RGB(BaseModel):
    r: int = Field(ge=0, le=255, description="Red, 0-255", examples=[255])
    g: int = Field(ge=0, le=255, description="Green, 0-255", examples=[0])
    b: int = Field(ge=0, le=255, description="Blue, 0-255", examples=[0])


class YUV(BaseModel):
    y: float = Field(description="Luma (brightness), 0-255")
    u: float = Field(description="Blue-difference chroma (B - Y)")
    v: float = Field(description="Red-difference chroma (R - Y)")


class ChromaMode(str, Enum):
    # An Enum shows up as a dropdown in /docs, and anything else is rejected.
    full = "4:4:4"
    half_horizontal = "4:2:2"
    half_both = "4:2:0"


class JPEGResult(BaseModel):
    width: int
    height: int
    quality: int
    blocks: int = Field(description="Number of 8x8 blocks encoded")
    original_values: int = Field(description="Pixels in the image (values before compression)")
    rle_pairs: int = Field(description="Compressed size: (value, count) RLE pairs over all blocks")
    mse: float = Field(description="Mean squared error vs the original")
    psnr_db: float | None = Field(description="PSNR in dB; null if the image came back identical (infinite PSNR)")


class FFmpegJPEGResult(BaseModel):
    width: int
    height: int
    quality: int = Field(description="FFmpeg -q:v used (2 = best, 31 = smallest)")
    gray: bool = Field(description="True if the image was converted to grayscale first")
    file_size_bytes: int = Field(description="Size of the .jpg file FFmpeg wrote")
    mse: float = Field(description="Mean squared error vs the original")
    psnr_db: float | None = Field(description="PSNR in dB; null if identical (infinite PSNR)")

class BattleCodecResult(BaseModel):
    file_size_bytes: int
    psnr_db: float | None
    ssim: float


class BattleResult(BaseModel):
    target_size_bytes: int
    jpeg: BattleCodecResult
    jpeg2000: BattleCodecResult


class VideoInfo(BaseModel):
    codec: str | None
    profile: str | None
    width: int | None
    height: int | None
    pixel_format: str | None
    bitrate: int | None = Field(description="Video stream bitrate in bits per second")
    duration: float | None = Field(description="Duration in seconds")
    fps: float | None


class Track(BaseModel):
    index: int
    type: str
    codec: str | None


class VideoTracks(BaseModel):
    total_tracks: int
    video_tracks: int
    audio_tracks: int
    subtitle_tracks: int
    tracks: list[Track]


class JobStatus(BaseModel):
    id: str
    status: Literal["queued", "running", "done", "error"]
    step: str = Field(description="What it is doing now. VP8 and VP9 analyse the video first")
    progress: float = Field(description="Progress of the current step, 0-100. Stays at 0 while analysing")
    error: str | None = Field(description="Why the job failed")
    seconds: float | None = Field(description="Time the conversion took")
    size_bytes: int | None = Field(description="Size of the result")
    result_url: str | None = Field(description="Where to download the result, when it is done")
    stream_url: str | None = Field(None, description="Master playlist of the HLS stream, for ladders made with hls")


class GOPFrame(BaseModel):
    index: int = Field(description="Zero-based position in presentation order")
    type: str
    size_bytes: int = Field(description="Encoded packet size reported by ffprobe")


class VideoGOP(BaseModel):
    total_frames: int
    counts: dict[str, int]
    frames: list[GOPFrame]
