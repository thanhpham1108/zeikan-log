"""Offline PaddleOCR-VL-1.8 spotting for Apple Silicon. One cropped image per process."""

import json
import sys
from pathlib import Path

import mlx.core as mx
from mlx_vlm import generate, load
from mlx_vlm.prompt_utils import apply_chat_template
from mlx_vlm.utils import prepare_inputs
from PIL import Image

MAX_PIXELS = 512 * 28 * 28
MAX_TOKENS = 1536


def main():
    path = Path(__file__).resolve().parents[2] / ".local/paddle-mlx-6bit"
    # Fail before load if the local install is missing. Never resolve a remote repository.
    config = json.loads((path / "config.json").read_text())
    if config["quantization"]["bits"] != 6 or not (path / "model.safetensors").is_file():
        raise SystemExit(2)
    mx.set_memory_limit(3 * 1024**3)
    mx.set_cache_limit(128 * 1024**2)
    image = Image.open(sys.stdin.buffer, formats=["PNG"]).convert("RGB")
    model, processor = load(str(path), trust_remote_code=False)
    prompt = apply_chat_template(processor, model.config, "Spotting:", num_images=1)
    inputs = prepare_inputs(
        processor,
        images=[image],
        prompts=prompt,
        max_pixels=MAX_PIXELS,
        add_special_tokens=False,
    )
    if (
        inputs["pixel_values"].size > MAX_PIXELS * 3 * 2
        or inputs["image_grid_thw"].prod().item() > 512 * 4
    ):
        raise SystemExit(2)
    inputs["mask"] = inputs.pop("attention_mask", None)
    result = generate(
        model, processor, prompt, **inputs, max_tokens=MAX_TOKENS, temperature=0.0, verbose=False
    )
    if result.finish_reason != "stop":
        raise SystemExit(2)
    sys.stdout.buffer.write(result.text.encode("utf-8"))


if __name__ == "__main__":
    main()
