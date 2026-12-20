"""Offline, single-image PaddleOCR-VL-1.8 inference in a separate Python environment."""

import sys
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor


def main():
    path = Path(__file__).resolve().parents[2] / ".local/paddle-1.8"
    image = Image.open(sys.stdin.buffer, formats=["PNG"]).convert("RGB")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    if device == "mps":
        torch.mps.set_per_process_memory_fraction(0.45)
    model = (
        AutoModelForImageTextToText.from_pretrained(
            path,
            dtype=torch.float16 if device == "mps" else torch.float32,
            local_files_only=True,
            trust_remote_code=False,
            attn_implementation="eager",
        )
        .to(device)
        .eval()
    )
    processor = AutoProcessor.from_pretrained(path, local_files_only=True, trust_remote_code=False)
    messages = [
        {
            "role": "user",
            "content": [{"type": "image", "image": image}, {"type": "text", "text": "Spotting:"}],
        }
    ]
    inputs = processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
        processor_kwargs={
            "images_kwargs": {
                "size": {
                    "shortest_edge": processor.image_processor.size["shortest_edge"],
                    "longest_edge": 512 * 28 * 28,
                }
            }
        },
    )
    if inputs["pixel_values"].numel() > 512 * 28 * 28 * 3 * 2:
        raise SystemExit(2)
    inputs = inputs.to(device)
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=1536, use_cache=True, do_sample=False)
    ids = output[0, inputs["input_ids"].shape[-1] :].tolist()
    if not ids or ids[-1] != processor.tokenizer.eos_token_id:
        raise SystemExit(2)
    sys.stdout.buffer.write(processor.decode(ids[:-1]).encode("utf-8"))


if __name__ == "__main__":
    main()
