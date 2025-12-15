import torch
import torchaudio.transforms as transforms
from transformers import WhisperProcessor, WhisperForConditionalGeneration
from pydub import AudioSegment
from pydub.silence import split_on_silence
from pathlib import Path
import soundfile as sf
import numpy as np

# ----------------------
#   РЕЗКА ПО ТИШИНЕ
# ----------------------

def split_audio_by_silence(audio_path, min_silence_ms=700, silence_thresh=-50):
    audio = AudioSegment.from_file(audio_path)

    fragments = split_on_silence(
        audio,
        min_silence_len=min_silence_ms,
        silence_thresh=silence_thresh
    )

    return fragments


# ----------------------
#     WHISPER
# ----------------------

device = "cuda" if torch.cuda.is_available() else "cpu"

# БАЗОВАЯ ДИРЕКТОРИЯ ПРОЕКТА (там где manage.py)
BASE_DIR = Path(__file__).resolve().parent.parent

# Твои пути к модели и процессору
WHISPER_MODEL_DIR = BASE_DIR / "all-streaming-whisper-small-ky" / "checkpoint-4000"
WHISPER_PROCESSOR_DIR = BASE_DIR / "all-streaming-whisper-small-ky"

# если хочешь абсолютными путями, можно так:
# WHISPER_MODEL_DIR = Path(r"E:\uarwhisper_v2\all-streaming-whisper-small-ky\checkpoint-4000")
# WHISPER_PROCESSOR_DIR = Path(r"E:\uarwhisper_v2\all-streaming-whisper-small-ky")

_processor = None
_model = None


def _load_whisper():
    """
    Ленивая загрузка твоей локальной модели и процессора.
    """
    global _processor, _model

    if _processor is not None and _model is not None:
        return _processor, _model

    print(f"[Whisper] Загружаю процессор из: {WHISPER_PROCESSOR_DIR}")
    _processor = WhisperProcessor.from_pretrained(str(WHISPER_PROCESSOR_DIR))

    print(f"[Whisper] Загружаю модель из: {WHISPER_MODEL_DIR}")
    _model = WhisperForConditionalGeneration.from_pretrained(str(WHISPER_MODEL_DIR)).to(device)

    return _processor, _model


def transcribe(fragment_path: str) -> str:
    """
    Загружает WAV через soundfile (обходит баг torchaudio на Windows),
    ресэмплит до 16k, отправляет в Whisper.
    """
    try:
        processor, model = _load_whisper()
    except Exception as e:
        print(f"[Whisper] Ошибка загрузки модели: {e}")
        return ""

    # ---- читаем WAV не через torchaudio, а через soundfile ----
    audio_data, sr = sf.read(fragment_path, dtype="float32")

    # если стерео — усредняем в моно
    if len(audio_data.shape) == 2:
        audio_data = np.mean(audio_data, axis=1)

    # приводим форму к (1, N)
    waveform = torch.from_numpy(audio_data).unsqueeze(0)

    # ресэмплинг до 16k
    if sr != 16000:
        resampler = transforms.Resample(orig_freq=sr, new_freq=16000)
        waveform = resampler(waveform)

    # Whisper хочет numpy
    inputs = processor(
        waveform.squeeze().numpy(),
        sampling_rate=16000,
        return_tensors="pt"
    )

    inputs = {k: v.to(device) for k, v in inputs.items()}

    with torch.no_grad():
        output = model.generate(**inputs)

    text = processor.decode(output[0], skip_special_tokens=True)
    return text.strip()