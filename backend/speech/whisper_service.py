"""
Speech-to-Text (STT) Service for AI-Assisted Telemedicine Kiosk.
Primary Engine: OpenAI Whisper API (model 'whisper-1') with explicit language code.
Graceful Fallback: Local faster-whisper (small, CPU, int8) when API key is missing or offline.
"""

import os
import io
import tempfile
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Global singleton for local faster-whisper model
_whisper_model_instance = None


def get_whisper_model():
    """
    Get or lazily initialize the singleton faster-whisper model.
    Uses 'small' model on CPU with int8 quantization for optimal Mac/CPU performance.
    """
    global _whisper_model_instance
    if _whisper_model_instance is None:
        try:
            logger.info("Loading local faster-whisper model ('small', device='cpu', compute_type='int8')...")
            from faster_whisper import WhisperModel
            _whisper_model_instance = WhisperModel(
                "small",
                device="cpu",
                compute_type="int8"
            )
            logger.info("Local faster-whisper model loaded successfully.")
        except Exception as e:
            logger.error("Failed to load faster-whisper model: %s", str(e))
            raise e
    return _whisper_model_instance


def preload_whisper_model():
    """
    Eagerly load the faster-whisper model into memory on server startup.
    """
    try:
        get_whisper_model()
        return True
    except Exception as e:
        logger.warning("Eager faster-whisper model preload failed: %s", str(e))
        return False


def _transcribe_with_openai(audio_bytes: bytes, filename: str, ext: str, language: Optional[str]) -> Optional[str]:
    """Attempt speech transcription using OpenAI Whisper API."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    # 1. Try official OpenAI SDK client
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = filename

        kwargs = {
            "model": "whisper-1",
            "file": audio_file
        }
        if language and language in ["en", "hi", "kn", "te"]:
            kwargs["language"] = language

        transcript_obj = client.audio.transcriptions.create(**kwargs)
        transcribed_text = getattr(transcript_obj, "text", str(transcript_obj)).strip()
        if transcribed_text:
            return transcribed_text
    except Exception as sdk_err:
        logger.warning("OpenAI SDK transcription failed (%s), attempting HTTPS fallback.", sdk_err)

    # 2. Direct HTTPS fallback
    try:
        import requests
        url = "https://api.openai.com/v1/audio/transcriptions"
        headers = {
            "Authorization": f"Bearer {api_key}"
        }
        mime_map = {
            ".webm": "audio/webm",
            ".wav": "audio/wav",
            ".mp3": "audio/mpeg",
            ".mp4": "audio/mp4",
            ".m4a": "audio/mp4",
            ".ogg": "audio/ogg"
        }
        content_type = mime_map.get(ext, "audio/webm")
        files = {
            "file": (filename, io.BytesIO(audio_bytes), content_type)
        }
        data = {
            "model": "whisper-1"
        }
        if language and language in ["en", "hi", "kn", "te"]:
            data["language"] = language

        response = requests.post(url, headers=headers, files=files, data=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            return result.get("text", "").strip()
        else:
            logger.warning("OpenAI HTTP API returned status %s: %s", response.status_code, response.text[:200])
    except Exception as http_err:
        logger.warning("OpenAI HTTP fallback failed: %s", http_err)

    return None


def _transcribe_with_faster_whisper(audio_bytes: bytes, ext: str, language: Optional[str]) -> Optional[str]:
    """Transcribe audio using local faster-whisper model."""
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tf.write(audio_bytes)
            tf.flush()
            temp_path = tf.name

        model = get_whisper_model()
        transcribe_kwargs = {
            "beam_size": 5,
            "task": "transcribe",
            "vad_filter": True,
            "vad_parameters": dict(min_silence_duration_ms=500),
        }
        lang_code = (language or "").strip().lower()
        if lang_code in ["en", "te", "hi", "kn"]:
            transcribe_kwargs["language"] = lang_code

        segments, _ = model.transcribe(temp_path, **transcribe_kwargs)
        transcribed_text = " ".join([seg.text.strip() for seg in segments if seg.text.strip()]).strip()
        return transcribed_text or None
    except Exception as e:
        logger.error("Local faster-whisper transcription error: %s", str(e))
        return None
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


def transcribe_audio(audio_bytes: bytes, filename: str = "audio.webm", language: Optional[str] = None) -> Dict[str, Any]:
    """
    Transcribe microphone audio with resilient dual-engine fallback:
    1. Primary: OpenAI Whisper API ('whisper-1')
    2. Fallback: Local faster-whisper (CPU int8)
    """
    if not audio_bytes or len(audio_bytes) < 64:
        return {
            "success": False,
            "transcript": "",
            "text": "",
            "engine": "none",
            "error": "Audio recording is empty or too short. Please speak clearly and try again."
        }

    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".webm", ".wav", ".mp3", ".mp4", ".m4a", ".ogg"]:
        ext = ".webm"

    # Step 1: Try OpenAI Whisper API (if configured)
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key and not api_key.startswith("your-"):
        logger.info("Attempting primary STT with OpenAI Whisper API (language=%s)...", language)
        transcript = _transcribe_with_openai(audio_bytes, filename, ext, language)
        if transcript:
            return {
                "success": True,
                "transcript": transcript,
                "text": transcript,
                "engine": "openai-whisper",
                "error": None
            }
        logger.warning("OpenAI Whisper API failed or unavailable. Falling back to local faster-whisper.")

    # Step 2: Fallback to local faster-whisper
    logger.info("Attempting offline fallback STT with local faster-whisper (language=%s)...", language)
    local_transcript = _transcribe_with_faster_whisper(audio_bytes, ext, language)
    if local_transcript:
        return {
            "success": True,
            "transcript": local_transcript,
            "text": local_transcript,
            "engine": "faster-whisper",
            "error": None
        }

    return {
        "success": False,
        "transcript": "",
        "text": "",
        "engine": "failed",
        "error": "Could not recognize any speech in the audio. Please check your microphone, speak clearly, or enter symptoms using text."
    }
