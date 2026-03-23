# ExplorAI Forence — Explicação Completa do Sistema

## O que é este projeto?

Este projeto é um **detector forense de imagens geradas por Inteligência Artificial**. Ele recebe uma imagem e responde: *"Esta imagem foi feita por uma IA ou por uma câmera real?"* — e **explica o porquê**.

---

## Arquitetura Geral (Como as peças se encaixam)

```
┌─────────────────────────────────────────────────────────────┐
│                    FRONTEND (React/Vite)                     │
│             Upload de Imagem → Dashboard de Resultados       │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP POST /analysis/analyze
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                 FASTAPI (backend/app/main.py)                │
│  ┌──────────┐  ┌──────────┐  ┌─────────────┐               │
│  │ Auth     │  │ Rate     │  │ CORS        │               │
│  │ Bearer   │  │ Limit    │  │ Middleware   │               │
│  └────┬─────┘  └────┬─────┘  └─────────────┘               │
│       └──────┬───────┘                                       │
│              ▼                                               │
│  ┌─────────────────────────────────────────────────┐        │
│  │         Router: analysis.py                      │        │
│  │  1. Autentica no PocketBase                      │        │
│  │  2. Verifica créditos                            │        │
│  │  3. Chama analyze_image() em thread              │        │
│  │  4. Roda 5 Agentes (Manager + 4 Especialistas)   │        │
│  │  5. Supervisor LLM sintetiza tudo                │        │
│  │  6. Monta resposta + salva log                   │        │
│  └──────┬──────────┬───────────┬──────────┬─────────┘        │
│         │          │           │          │                  │
│  ┌──────▼───┐      │           │          │                  │
│  │ MANAGER  │ (Se não for óbvio, delega)  │                  │
│  │ CERTEIRO │      │           │          │                  │
│  └──────┬───┘      │           │          │                  │
│         │          │           │          │                  │
│         ▼          ▼           ▼          ▼                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ELA Agent │ │Noise/FFT │ │Metadata  │ │ML ViT    │       │
│  │(Python)  │ │Agent     │ │Agent     │ │Agent     │       │
│  │Compressão│ │PRNU+CFA  │ │EXIF+C2PA │ │Custom Mod│       │
│  └────┬─────┘ └────┬─────┘ └──────┬───┘ └──────┬───┘       │
│       └─────────┬──┴──────────────┴────────────┘            │
│                 ▼                                            │
│  ┌──────────────────────────────────────────────┐           │
│  │        SUPERVISOR (Groq LLM)                  │           │
│  │  Sintetiza relatórios → Explicação rica        │           │
│  │  NÃO muda a decisão do engine forense         │           │
│  └──────────────────────────────────────────────┘           │
│                 │                                            │
│  ┌──────────────┴───────────────────────────────┐           │
│  │         ENGINE FORENSE (forense.py)           │           │
│  │  Decisão FINAL: fake_score + fórmula calibrada│           │
│  └──────────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    POCKETBASE (Banco de Dados)               │
│     Coleções: users, credits, analyses                       │
└─────────────────────────────────────────────────────────────┘
```

---

## Os 3 Pilares do Sistema

### 1. Engine Forense (`backend/app/services/forense.py`)

O cérebro **matemático** do sistema. Ele NÃO usa IA para detectar — usa **física e matemática**:

| Técnica | O que faz | Analogia simples |
|---|---|---|
| **ELA** (Error Level Analysis) | Comprime a imagem em JPEG e compara com o original | Como apertar e soltar uma esponja — se voltar diferente, foi alterada |
| **PRNU** (Photo-Response Non-Uniformity) | Mede o "ruído" microscópico do sensor | Como uma impressão digital da câmera — IA não tem |
| **CFA** (Color Filter Array) | Verifica se os pixels seguem o padrão Bayer de câmeras | Câmeras reais têm um grid de cores específico |
| **FFT** (Transformada de Fourier) | Analisa frequências repetitivas na imagem | Como detectar um padrão de "impressora" invisível |
| **Metadados EXIF** | Procura dados da câmera (lente, ISO, exposição) | Como verificar o "RG" da foto |

**Resultado**: Um dicionário com scores numéricos (ela_score, prnu_var, fake_score, etc.)

### 2. Machine Learning (`backend/app/services/ml_service.py`)

Uma **rede neural** (Vision Transformer - ViT) treinada especificamente para detectar imagens de IA:

- **Modelo base**: `umm-maybe/AI-image-detector` (pré-treinado no Hugging Face)
- **Modelo customizado**: Treinado por nós com 20GB de imagens reais/IA (97.87% accuracy)
- **Auto-loader**: Tenta carregar o modelo local primeiro, senão usa o da nuvem
- **Anti-overfitting**: Score máximo limitado a 0.85 para evitar falsa confiança

### 3. Sistema Multi-Agentes (`backend/agents/` + `backend/crew/`)

O **cérebro inteligente** que interpreta os dados:

```
analyze_image() → Métricas brutas (números)
       │
       ▼
ForensicSupervisor (CrewAI + Groq LLM)
       │
       ▼
"Esta imagem provavelmente foi gerada por IA porque
 o ruído do sensor é artificialmente limpo (PRNU=0.8),
 a compressão mostra anomalias (ELA=0.95), e a rede
 neural confirma com 92% de certeza."
```

**O Supervisor NÃO faz cálculos** — ele **interpreta** os cálculos já feitos pelo forense.

---

## Fluxo de uma Requisição (Passo a Passo)

1. **Usuário** faz upload de uma imagem no frontend
2. **FastAPI** recebe a imagem como multipart/form-data
3. **SlowAPI** verifica se o IP não excedeu 5 requests/minuto
4. **PocketBase** autentica o token Bearer e verifica créditos
5. **forense.py** analisa a imagem (ELA, PRNU, CFA, FFT, Metadados)
6. **ml_service.py** roda o modelo ViT para classificação neural
7. **Fórmula Híbrida** funde todas as métricas em um `fake_score` (0 a 1)
8. **CrewAI Supervisor** interpreta as métricas e gera explicação em português
9. Se `classification == "Provável IA"`: desconta 1 crédito
10. Resposta JSON é montada e devolvida ao frontend
11. Log é salvo no PocketBase (fire-and-forget)

---

## Estrutura de Pastas Principal

```
ia-forensic-detector/
├── backend/
│   ├── agents/                    # Sistema Multi-Agentes CrewAI
│   │   ├── base_agent.py          #   Factory do LLM (Groq)
│   │   └── supervisor_agent.py    #   Agente Juiz + SupervisorVerdict
│   ├── crew/
│   │   └── forensic_crew.py       #   Orquestração do Crew + fallback
│   ├── tools/
│   │   └── forensic_tools.py      #   Formatador de relatórios
│   ├── app/
│   │   ├── core/config.py         #   Configurações (Pydantic Settings)
│   │   ├── routers/analysis.py    #   Endpoint POST /analyze
│   │   ├── schemas/               #   Request e Response tipados
│   │   ├── services/
│   │   │   ├── forense.py         #   Engine forense (6 técnicas)
│   │   │   ├── ml_service.py      #   ViT Model (Hugging Face)
│   │   │   └── pocketbase_service.py  # Auth, créditos, logs
│   │   └── main.py                #   Startup FastAPI + lifespan
│   ├── .env                       #   Variáveis secretas
│   └── requirements.txt           #   Dependências Python
├── frontend/                      #   React/Vite (em construção)
├── tests/
│   ├── evaluate_detector.py       #   Bateria de testes (--crew)
│   ├── ground_truth.csv           #   Rótulos verdadeiros
│   └── images/                    #   Dataset de teste
├── meu_modelo_forense_v1/         #   Modelo ViT treinado localmente
└── CHANGELOG.md                   #   Histórico de alterações
```

---

## Como Rodar o Projeto

### 1. Instalar Dependências
```bash
cd backend
uv pip install -r requirements.txt
```

### 2. Configurar o .env
```env
POCKETBASE_URL=http://127.0.0.1:8090
GROQ_API_KEY=gsk_xxxxx  # Pegue em console.groq.com
```

### 3. Subir o PocketBase
```bash
docker-compose up -d
```

### 4. Rodar a API
```bash
uvicorn backend.app.main:app --reload
```

### 5. Rodar os Testes
```bash
# Modo padrão (sem CrewAI)
python tests/evaluate_detector.py

# Modo CrewAI (com Supervisor)
python tests/evaluate_detector.py --crew
```

---

## Glossário Técnico

| Termo | Significado |
|---|---|
| **ELA** | Error Level Analysis — detecta manipulações por diferença de compressão |
| **PRNU** | Photo-Response Non-Uniformity — "impressão digital" do sensor da câmera |
| **CFA** | Color Filter Array — padrão Bayer de interpolação de cores |
| **FFT** | Fast Fourier Transform — análise de frequências da imagem |
| **ViT** | Vision Transformer — rede neural para classificação de imagens |
| **CrewAI** | Framework para criar sistemas de agentes autônomos |
| **Groq** | Provedor de inferência LLM ultrarrápido |
| **PocketBase** | Banco de dados leve com auth embutido |
| **fake_score** | Score final de 0 a 1 (quanto maior, mais provável ser IA) |
| **Fallback** | Mecanismo de segurança que entra em ação quando algo falha |

---

## Roadmap de Desenvolvimento

### [FASE 1] FUNDAÇÃO (Concluída)
- [x] Motor Forense (ELA, PRNU, CFA, FFT).
- [x] Integração com Machine Learning (ViT).
- [x] Backend FastAPI e Banco de Dados PocketBase.

### [FASE 2] AGENTES E EXPLICAÇÃO (Sprint 1-4)
- [x] **Sprint 1**: Agente Supervisor (LLM Groq) e estruturação do CrewAI.
- [x] **Sprint 2**: 3 Agentes Especialistas (ELA, Noise/FFT, Metadata).
- [x] **Sprint 3**: Agente ML ViT (Custom) + Agente Manager (Certeiro) + Paralelismo.
- [x] **Sprint 4**: Integração Frontend (Júri de IAs) e Estratégia Freemium (3 créditos/dia + Ocultação de laudos).

### [FASE 3] MONETIZAÇÃO E ESCALA (Futuro)
- [ ] **Sprint 5**: Geração de Relatório PDF Profissional (Laudo Forense Pago).
- [ ] **Sprint 6**: Integração de Pagamentos (Mercado Pago/Stripe).
- [ ] **Sprint 7**: Analisador de Vídeos IA (Deepfake Detection).
- [ ] **Sprint 8**: Extensão de Browser e Dashboard Pro.

---
*ExplorAI Forence — Inteligência Artificial a serviço da verdade.*
