import io
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.services.orchestrator import AdaptiveOrchestrator


orchestrator = AdaptiveOrchestrator()


def run_image_test(image_path: str, description: str) -> None:
    path = Path(image_path)
    print(f"\n{'=' * 60}")
    print(f"TESTE: {description}")
    print(f"Arquivo: {image_path}")

    if not path.exists():
        print("Status             : SKIPPED (arquivo nao encontrado)")
        print(f"{'=' * 60}")
        return

    image_bytes = path.read_bytes()
    img = Image.open(io.BytesIO(image_bytes))

    start = time.time()
    result = orchestrator.analyze(img, image_bytes)
    duration = (time.time() - start) * 1000

    print(f"Tipo detectado     : {result.get('image_type')}")
    print(f"Early Exit         : {result.get('early_exit', False)}")

    if result.get("early_exit"):
        print(f"Classificacao      : {result.get('classification')}")
        print(f"Fake Score         : {result.get('fake_score')}")
    else:
        route = result.get("route_config", {})
        print(f"Motores ativados   : {route.get('motors')}")
        print(f"Pesos ConvNeXt     : {route.get('weights', {}).get('convnext')}")

    profile = result.get("profile", {})
    if profile:
        print(f"Resolucao          : {profile.get('width')}x{profile.get('height')}")
        print(
            f"JPEG quality est.  : {round(profile.get('jpeg_quality_estimate', 0), 2)}"
        )
        print(f"EXIF forte         : {profile.get('has_strong_exif', False)}")

    print(f"Tempo de orquestr. : {duration:.1f} ms")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    test_images = [
        ("backend/app/tests/fixtures/foto_edge60pro.jpg", "Foto real do Edge 60 Pro"),
        ("backend/app/tests/fixtures/print_instagram.png", "Print de Instagram"),
        ("backend/app/tests/fixtures/retrato_selfie.jpg", "Retrato/Selfie"),
        ("backend/app/tests/fixtures/paisagem.jpg", "Paisagem"),
        ("backend/app/tests/fixtures/imagem_ia_flux.jpg", "Imagem gerada por IA"),
    ]

    for path, desc in test_images:
        run_image_test(path, desc)
