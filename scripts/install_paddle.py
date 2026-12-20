"""Install the optional isolated PaddleOCR-VL runtime and pinned local model."""

import argparse
import hashlib
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".local"
REVISION = "7ce6ff8e4aac449e61f6086641912161b09216ae"
FILES = {
    "added_tokens.json": "d6c4f5455c5a5f4fe27fc12fcb48e1823829ace3cf43c64fd9f08199e0c91a73",
    "chat_template.jinja": "2f27812dab7f333e471884e0c803d807f11953d5453140dfb1aaba234f872bc8",
    "config.json": "7dc0128ff592e66934f0894d894fef61a960a9446995801ff98c895b77c0c7f3",
    "generation_config.json": "f688e88f7f102d267e2d4b774b521f019f92ad279ad4b9cfbf7d1fd9f6abd28c",
    "model.safetensors": "f81de9c1db9fa5efcc0e7b330ae139303293706c071bbaeea2b0e8cd21c66b61",
    "preprocessor_config.json": "111872ab1e8bb7fd040ac5087bfced7ab8f011f02139b088cba294964c3b1d0e",
    "processor_config.json": "1568858960a9760c54431dae693a6152e601ff55cdf6d2eab97a4a99958faea0",
    "special_tokens_map.json": "215bf3a1b155fafe3497f8790bedf280af92d29c2f0286c2f87a5c78baff8f7c",
    "tokenizer.json": "c8a215a59183d0d0781adc33bacd3ce6162716f7fd568fb30234a74d69803a7d",
    "tokenizer.model": "34ef7db83df785924fb83d7b887b6e822a031c56e15cff40aaf9b982988180df",
    "tokenizer_config.json": "60a639c9e6933f4b4f14fa53a57bc15eb3d14ea6909637577582c27975d37c23",
}

MLX_REVISION = "1dd76e1d0dcf768898c3b7fc362ffe949bd7c8d2"
MLX_FILES = {
    "LICENSE": "b8c4d7deccd236af023af1c88c4d4e8f0fc2f41914e0fb23a3ec9678fb5a8456",
    "added_tokens.json": "d6c4f5455c5a5f4fe27fc12fcb48e1823829ace3cf43c64fd9f08199e0c91a73",
    "chat_template.jinja": "2f27812dab7f333e471884e0c803d807f11953d5453140dfb1aaba234f872bc8",
    "config.json": "44221c7a1b0ab72e843259bddffb111ce86456c02b47da50d9338a46092f96b4",
    "generation_config.json": "f688e88f7f102d267e2d4b774b521f019f92ad279ad4b9cfbf7d1fd9f6abd28c",
    "model.safetensors": "8ec0b54b93fd382363d65cbad4b604b43ebbad030ee83e079aa7a0d90efc5ca5",
    "model.safetensors.index.json": "7e54d8df9e31f154f721cbd77c3903641379a33d6c4bacae035a7d4370524abc",
    "preprocessor_config.json": "111872ab1e8bb7fd040ac5087bfced7ab8f011f02139b088cba294964c3b1d0e",
    "processor_config.json": "37e0b148483ccbd862ec95e5a4ccd9d5a6a8e79e8b49db95eeefcb94fcb436e2",
    "special_tokens_map.json": "215bf3a1b155fafe3497f8790bedf280af92d29c2f0286c2f87a5c78baff8f7c",
    "tokenizer.json": "c8a215a59183d0d0781adc33bacd3ce6162716f7fd568fb30234a74d69803a7d",
    "tokenizer_config.json": "166973d1c25b8362213b2c8959327308bb9f013e884ee50ebf268c34ab15120e",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mlx-6bit", action="store_true", help="Use MLX on Apple Silicon")
    args = parser.parse_args()
    if args.mlx_6bit:
        if sys.platform != "darwin" or platform.machine() != "arm64":
            parser.error("MLX requires an Apple Silicon Mac with native arm64 Python.")
        repo = "mlx-community/PaddleOCR-VL-1.8-6bit"
        revision, files = MLX_REVISION, MLX_FILES
        model, env = STATE / "paddle-mlx-6bit", STATE / "paddle-mlx-env"
        packages = [
            "mlx-vlm==0.8.5",
            "mlx==0.33.0",
            "transformers==5.27.1",
            "pillow==13.0.0",
            "numpy==2.5.5",
        ]
    else:
        repo = "PaddlePaddle/PaddleOCR-VL-1.8"
        revision, files = REVISION, FILES
        model, env = STATE / "paddle-1.8", STATE / "paddle-env"
        packages = ["transformers[torch,vision]==5.25.0", "torch==2.16.0", "torchvision==0.29.2"]
    model.mkdir(parents=True, exist_ok=True)
    python = env / "bin/python"
    if not python.exists():
        subprocess.run(["uv", "venv", "--python", "3.12", env], check=True)
    subprocess.run(["uv", "pip", "install", "--python", python, *packages], check=True)
    for name, expected in files.items():
        path = model / name
        if path.is_file() and digest(path) == expected:
            continue
        url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}"
        temp = model / (name + ".part")
        subprocess.run(
            [
                "curl",
                "--proto",
                "=https",
                "-fsSL",
                "--retry",
                "3",
                "--retry-all-errors",
                "-o",
                temp,
                url,
            ],
            check=True,
        )
        if digest(temp) != expected:
            raise SystemExit(f"Unexpected checksum for {name}")
        temp.replace(path)
    print(f"{repo} verified.")


if __name__ == "__main__":
    main()
