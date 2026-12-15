# ExplorAI Forence — Detector Forense de Imagens IA

O **ExplorAI Forence** é uma solução avançada de nível profissional projetada para identificar manipulações digitais e imagens geradas por Inteligência Artificial (Deepfakes, Midjourney, DALL-E, Flux, etc.). Através de um "ensemble" híbrido, a plataforma combina modelos de **Deep Learning (Vision Transformers)** com **Heurísticas Forenses Clássicas** para fornecer um veredito preciso e detalhado.

## Arquitetura do Pipeline

```mermaid
flowchart LR
    UI["React 19 + Tailwind v4"] --> API["FastAPI Backend"]
    API --> ViT["PyTorch ViT Classifier"]
    API --> Forensics["Forense Clássica (ELA / FFT / PRNU-CFA)"]
    ViT --> Decision["Motor de Decisão & Veto"]
    Forensics --> Decision
    Decision --> DB["PocketBase + Logs"]
```

## 🚀 Diferenciais Técnicos

Diferente de detectores baseados apenas em ML que falham com filtros de beleza modernos, o ExplorAI utiliza:

- **Veto de Evidência Física (Porto Seguro):** Prioriza assinaturas de hardware (ruído de sensor PRNU e filtros CFA) para evitar falsos positivos em fotos reais.
- **Detecção de Beauty Filters:** Identifica suavização de pele comum em smartphones para não confundir tratamento de imagem com geração por IA.
- **ELA (Error Level Analysis):** Identifica discrepâncias de compressão JPEG em áreas específicas.
- **FFT (Fast Fourier Transform):** Analisa o domínio da frequência em busca de padrões repetitivos típicos de upscaling de IA.

## 📂 Estrutura do Projeto

```text
├── backend/                # API FastAPI (Processamento e ML)
├── frontend/               # Interface React 19 + Tailwind v4
├── dataset_treino/         # Base de dados para validação e treino
├── meu_modelo_forense_v1/  # Pesos do modelo ViT local
├── tests/                  # Scripts de avaliação de acurácia
└── scripts/                # Auditoria e utilitários
```

## 🛠️ Tecnologias

- **Backend:** FastAPI, PyTorch, Pillow, NumPy, SciPy.
- **Frontend:** React 19, TypeScript, Tailwind CSS v4, Zustand, TanStack Query v5.
- **Banco de Dados & Auth:** PocketBase.

## ⚙️ Como Executar

### Pré-requisitos
- Python 3.11+
- Node.js 18+
- PocketBase rodando em `http://127.0.0.1:8090`

### Backend
1. Entre na pasta `backend`.
2. Instale as dependências: `pip install -r requirements.txt`.
3. Inicie o servidor: `uvicorn app.main:app --reload`.

### Frontend
1. Entre na pasta `frontend`.
2. Instale as dependências: `pnpm install`.
3. Inicie o ambiente de dev: `pnpm dev`.

## 🧪 Avaliação do Algoritmo

Para verificar a acurácia atual do sistema, execute o script de avaliação:

```bash
python tests/evaluate_detector.py
```

---
*ExplorAI Forence — Transparência e Verdade na Era da IA.*
