import shutil
import subprocess
from pathlib import Path


def main():
    assets_dir = Path(__file__).resolve().parents[1] / "extension" / "public" / "assets"
    logo = assets_dir / "placement-copilot.svg"
    sharp = shutil.which("sharp")
    if sharp is None:
        raise SystemExit("Install sharp-cli (npm install --global sharp-cli@5) and run again.")

    for size in (16, 32, 48, 128):
        output = assets_dir / f"icon-{size}.png"
        subprocess.run(
            [sharp, "-i", str(logo), "-o", str(output), "-f", "png", "--density", "288", "resize", str(size)],
            check=True,
        )

    shutil.copyfile(logo, assets_dir / "favicon.svg")
    print("Generated Placement Copilot toolbar icons and favicon.")


if __name__ == "__main__":
    main()
