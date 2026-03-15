import os

base_dir = "c:/Projetos/ia-forensic-detector"

dirs = [
    "backend/app/core",
    "backend/app/models",
    "backend/app/schemas",
    "backend/app/routers",
    "backend/app/services",
    "backend/app/utils",
    "backend/alembic",
    "frontend/public",
    "frontend/src/app",
    "frontend/src/components",
    "frontend/src/lib",
    "frontend/src/hooks",
    "frontend/src/styles",
    "scripts"
]

files = [
    "backend/app/__init__.py",
    "backend/app/main.py",
    "backend/app/core/config.py",
    "backend/app/core/security.py",
    "backend/app/core/rate_limiter.py",
    "backend/app/models/analysis.py",
    "backend/app/schemas/request.py",
    "backend/app/schemas/response.py",
    "backend/app/routers/analysis.py",
    "backend/app/routers/report.py",
    "backend/app/services/forense.py",
    "backend/app/services/hive_client.py",
    "backend/app/services/illuminarty_client.py",
    "backend/app/services/pdf_generator.py",
    "backend/app/utils/image_processing.py",
    "backend/app/database.py",
    "backend/requirements.txt",
    "backend/Dockerfile",
    "frontend/public/manifest.json",
    "frontend/src/app/layout.tsx",
    "frontend/src/app/page.tsx",
    "frontend/src/components/UploadDropzone.tsx",
    "frontend/src/components/ResultCard.tsx",
    "frontend/src/components/ReportViewer.tsx",
    "frontend/src/components/Paywall.tsx",
    "frontend/src/lib/api.ts",
    "frontend/vite.config.ts",
    "frontend/package.json",
    "frontend/tsconfig.json",
    "frontend/tailwind.config.ts",
    "docker-compose.yml",
    ".env.example",
    ".gitignore",
    "README.md",
    "LICENSE",
    "scripts/seed_test_images.py"
]

for d in dirs:
    os.makedirs(os.path.join(base_dir, d), exist_ok=True)

for f in files:
    filepath = os.path.join(base_dir, f)
    with open(filepath, 'w') as file:
        pass

print("Estrutura criada com sucesso.")
