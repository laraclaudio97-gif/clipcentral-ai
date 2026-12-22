
import os
import tempfile
import subprocess
from pathlib import Path
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import imageio_ffmpeg

app = Flask(__name__)
CORS(app)
app.config["MAX_CONTENT_LENGTH"] = 450 * 1024 * 1024

@app.get("/health")
def health():
    return jsonify(status="ok")

@app.errorhandler(413)
def too_large(error):
    return jsonify(error="Video is too large."), 413

@app.post("/api/clip")
def create_clip():
    uploaded = request.files.get("video")

    if uploaded is None:
        return jsonify(error="Upload a video first."), 400

    try:
        start = float(request.form.get("start", "0"))
        end = float(request.form.get("end", "0"))
    except ValueError:
        return jsonify(error="Invalid timestamps."), 400

    if start < 0 or end <= start:
        return jsonify(error="End must be greater than start."), 400

    if end - start > 600:
        return jsonify(error="Maximum clip length is 10 minutes."), 400

    suffix = Path(uploaded.filename).suffix.lower()

    if suffix not in {".mp4", ".mov", ".m4v", ".webm", ".mkv"}:
        suffix = ".mp4"

    folder = tempfile.mkdtemp()
    source = os.path.join(folder, "source" + suffix)
    output = os.path.join(folder, "clip.mp4")

    try:
        uploaded.save(source)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

        command = [
            ffmpeg, "-y",
            "-ss", str(start),
            "-i", source,
            "-t", str(end-start),
            "-map", "0:v:0",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-c:a", "aac",
            "-movflags", "+faststart",
            output
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=900
        )

        if result.returncode != 0:
            return jsonify(error="Could not process this video."), 422

        return send_file(
            output,
            mimetype="video/mp4",
            as_attachment=True,
            download_name="clipcentral-clip.mp4"
        )

    except subprocess.TimeoutExpired:
        return jsonify(error="Processing timed out."), 408

    except Exception:
        app.logger.exception("Clip processing failed")
        return jsonify(error="Server processing error."), 500

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )
