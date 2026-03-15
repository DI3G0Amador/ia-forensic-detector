# Changelog - IA Forensic Detector

Este arquivo registra o passo a passo de todas as alterações e adições feitas no projeto, servindo como um log resumido para consultas rápidas.

## [0.1.0] - 2026-03-07

### Adicionado
- **Estrutura de Pastas**: Criada toda a árvore de diretórios base para backend e frontend.
- **Backend - FastAPI Init**: Implementado `backend/app/main.py` com as configurações básicas do FastAPI, CORS, e inclusão de routers iniciais.
- **Backend - Routers Iniciais**: Criados arquivos `backend/app/routers/analysis.py` e `backend/app/routers/report.py` com instâncias vazias de `APIRouter` para não quebrar importações.
- **Backend - Dependências Básicas**: Instalação do `pillow` e `numpy` com `uv` e gravação no `requirements.txt`.
- **Backend - Endpoint `/analysis/test`**: Adicionado endpoint inicial na rota de análise. O endpoint foi criado validando a estrutura e os tipos usando `fastapi.Body`.

### Modificado
- **Backend - App Module Imports**: Modificados os imports no `main.py` para usar caminhos relativos (`from .routers...`), permitindo rodar o `uvicorn` a partir do diretório raiz.
- **Backend - Endpoint `/analysis/test` (Base64)**: Atualizado o endpoint para aceitar uma `string` base64 de imagem, realizar a decodificação para bytes, validar a imagem com `Pillow`, Extrair medidas (Largura x Altura) e retornar as informações validadas num JSON mock, levantando erro `400` para imagem corrompida.
- **Backend - Endpoint `/analysis/test` (Docstrings)**: Reforço no exemplo da documentação sobre o envio do base64 sem o prefixo `data:image/...`.
- **Backend - Core Config**: Criada a classe global `Settings` (`backend/app/core/config.py`) usando `pydantic-settings` para carregamento de variáveis do arquivo `.env` de forma centralizada.

### Corrigido
- **Backend - Rotas Duplicadas**: O prefixo `/analysis` foi removido do `APIRouter()` interno no `analysis.py`, pois já era definido na chamada do `app.include_router()` em `main.py`, gerando erro `422` ao tentar acessar o caminho `POST /analysis/analysis/test`.
- **Backend - Schema de Request**: Substituído o uso de `fastapi.Body` por um `pydantic.BaseModel` na classe `TestAnalysisRequest`, garantindo o processamento correto do objeto JSON e impedindo o erro HTTP correspondente a Entidade Não Processável (422) no Swagger.
- **Backend - ModuleNotFoundError para Config**: Corrigido importação de `app.core.config` para o caminho relativo `.core.config` no `main.py` após refatoração da configuração, normalizando a execução via uvicorn a partir do diretório raiz.
- **Backend - Erro de validação Pydantic (.env)**: Criados arquivos `.env` e `.env.example` preenchidos com valores falsos padrão para atender aos atributos obrigatórios (`HIVE_API_KEY`, `ILLUMINARTY_API_KEY`, `SECRET_KEY`) que estavam travando a inicialização do fastapi/uvicorn.
- **Backend - Processamento Numpy em Analysis**: Adicionados a conversão da imagem para `numpy.ndarray` na rota `/analysis/test`, extraindo os dados de média de brilho (`np.mean`) e variância (`np.var`), além de combinar tais dados estatíscos base para processamento de um pontuador básico `fake_score`.
- **Backend - Função ELA Simples**: Implementado `simple_ela()` usando `Pillow` (salvamento em JPEG de q=95) e `numpy` para extração da taxa de diferença da compressão no `analysis.py`, com o valor sendo incluído no `fake_score`.
- **Backend - Serviço Forense**: Refatorada a lógica de análise de imagem e ELA do router para o serviço dedicado `backend/app/services/forense.py`, centralizando a regra de negócios na função `analyze_image()`. Corrigido também o import relativo `from ..services.forense` na rota.
- **Backend - Fórmula Forense Refinada**: Atualizado `backend/app/services/forense.py` para incluir o cálculo aproximado de entropia com base no desvio padrão (`np.std`). Refinada agressivamente a fórmula do `fake_score` com limiares rígidos no impacto do brilho e ELA, e penalidade heurística para detalhes exagerados em baixa iluminação. O modelo de resposta foi atualizado para retornar também a variável `entropy_approx`.
- **Backend - Revisão do Fake Score**: A fórmula do `fake_score` foi ajustada para lidar melhor com imagens complexas testadas em cenários reais, calibrando os pesos dinamicamente (dando mais relevância ao ELA e usando o FFT apenas em imagens com baixa entropia). Foi adicionado o campo de string `classification` que textualmente responde se a imagem é "Provável IA", "Provável real" ou "Incerto".
- **Backend - ELA Heatmap Vermelho**: A geração visual do diff ELA (`ela_heatmap_base64` e `ela_heatmap_full`) foi alterada para aplicar multi-contraste em cor vermelha (`(255, 0, 0)`), tornando mais visível as áreas detectadas (manipulações) e retornado na resposta da API novamente em qualidade `85`.
# Changelog - IA Forensic Detector

Este arquivo registra o passo a passo de todas as alterações e adições feitas no projeto, servindo como um log resumido para consultas rápidas.

## [0.1.0] - 2026-03-07

### Adicionado
- **Estrutura de Pastas**: Criada toda a árvore de diretórios base para backend e frontend.
- **Backend - FastAPI Init**: Implementado `backend/app/main.py` com as configurações básicas do FastAPI, CORS, e inclusão de routers iniciais.
- **Backend - Routers Iniciais**: Criados arquivos `backend/app/routers/analysis.py` e `backend/app/routers/report.py` com instâncias vazias de `APIRouter` para não quebrar importações.
- **Backend - Dependências Básicas**: Instalação do `pillow` e `numpy` com `uv` e gravação no `requirements.txt`.
- **Backend - Endpoint `/analysis/test`**: Adicionado endpoint inicial na rota de análise. O endpoint foi criado validando a estrutura e os tipos usando `fastapi.Body`.

### Modificado
- **Backend - App Module Imports**: Modificados os imports no `main.py` para usar caminhos relativos (`from .routers...`), permitindo rodar o `uvicorn` a partir do diretório raiz.
- **Backend - Endpoint `/analysis/test` (Base64)**: Atualizado o endpoint para aceitar uma `string` base64 de imagem, realizar a decodificação para bytes, validar a imagem com `Pillow`, Extrair medidas (Largura x Altura) e retornar as informações validadas num JSON mock, levantando erro `400` para imagem corrompida.
- **Backend - Endpoint `/analysis/test` (Docstrings)**: Reforço no exemplo da documentação sobre o envio do base64 sem o prefixo `data:image/...`.
- **Backend - Core Config**: Criada a classe global `Settings` (`backend/app/core/config.py`) usando `pydantic-settings` para carregamento de variáveis do arquivo `.env` de forma centralizada.

### Corrigido
- **Backend - Rotas Duplicadas**: O prefixo `/analysis` foi removido do `APIRouter()` interno no `analysis.py`, pois já era definido na chamada do `app.include_router()` em `main.py`, gerando erro `422` ao tentar acessar o caminho `POST /analysis/analysis/test`.
- **Backend - Schema de Request**: Substituído o uso de `fastapi.Body` por um `pydantic.BaseModel` na classe `TestAnalysisRequest`, garantindo o processamento correto do objeto JSON e impedindo o erro HTTP correspondente a Entidade Não Processável (422) no Swagger.
- **Backend - ModuleNotFoundError para Config**: Corrigido importação de `app.core.config` para o caminho relativo `.core.config` no `main.py` após refatoração da configuração, normalizando a execução via uvicorn a partir do diretório raiz.
- **Backend - Erro de validação Pydantic (.env)**: Criados arquivos `.env` e `.env.example` preenchidos com valores falsos padrão para atender aos atributos obrigatórios (`HIVE_API_KEY`, `ILLUMINARTY_API_KEY`, `SECRET_KEY`) que estavam travando a inicialização do fastapi/uvicorn.
- **Backend - Processamento Numpy em Analysis**: Adicionados a conversão da imagem para `numpy.ndarray` na rota `/analysis/test`, extraindo os dados de média de brilho (`np.mean`) e variância (`np.var`), além de combinar tais dados estatíscos base para processamento de um pontuador básico `fake_score`.
- **Backend - Função ELA Simples**: Implementado `simple_ela()` usando `Pillow` (salvamento em JPEG de q=95) e `numpy` para extração da taxa de diferença da compressão no `analysis.py`, com o valor sendo incluído no `fake_score`.
- **Backend - Serviço Forense**: Refatorada a lógica de análise de imagem e ELA do router para o serviço dedicado `backend/app/services/forense.py`, centralizando a regra de negócios na função `analyze_image()`. Corrigido também o import relativo `from ..services.forense` na rota.
- **Backend - Fórmula Forense Refinada**: Atualizado `backend/app/services/forense.py` para incluir o cálculo aproximado de entropia com base no desvio padrão (`np.std`). Refinada agressivamente a fórmula do `fake_score` com limiares rígidos no impacto do brilho e ELA, e penalidade heurística para detalhes exagerados em baixa iluminação. O modelo de resposta foi atualizado para retornar também a variável `entropy_approx`.
- **Backend - Revisão do Fake Score**: A fórmula do `fake_score` foi ajustada para lidar melhor com imagens complexas testadas em cenários reais, calibrando os pesos dinamicamente (dando mais relevância ao ELA e usando o FFT apenas em imagens com baixa entropia). Foi adicionado o campo de string `classification` que textualmente responde se a imagem é "Provável IA", "Provável real" ou "Incerto".
- **Backend - ELA Heatmap Vermelho**: A geração visual do diff ELA (`ela_heatmap_base64` e `ela_heatmap_full`) foi alterada para aplicar multi-contraste em cor vermelha (`(255, 0, 0)`), tornando mais visível as áreas detectadas (manipulações) e retornado na resposta da API novamente em qualidade `85`.
- **Backend - Endpoint Oficial `POST /analyze`**: Removido o endpoint de desenvolvimento `/test` em `analysis.py`, substituído pelo endpoint oficial `/analyze`. A resposta agregou campos cruciais para a aplicação web, gerando uma versão amigável à leitura do cálculo em base 100 (`ia_probability_percent` e `classification_text`) preservando as flags anteriores, incluindo também a chamada para a ação (`upsell_message`) para aquisição de relatórios pagos na UI.
- **Backend - Rate Limit e Freemium Mock**: Inserido o framework `slowapi` limitando em (5req/min) a rota `/analyze` por IP. O `main.py` foi atualizado com o Exception Handler para limites excedidos e injetado do router local. A inteligência do router agora avalia um limite estático diário (5 créditos fake por cliente logado `fake_db_credits`) que isenta as classificações normais e desconta 1 crédito quando a IA é detectada. Um response personalizado devolvido informando os `credits_remaining`, o booleano `credit_used` e a string `credit_message` para orientar o bloqueio pelo HTTP `403`.
- **Backend - Integração com PocketBase na `/analyze`**: Substituído o sistema de mock de créditos pela integração real com o PocketBase rodando localmente (porta 8090). A rota passou a exigir Header de Autenticação (`Authorization: Bearer <token>`), consumir a coleção `users` para identificação, gerenciar a franquia diária na coleção `credits` e registrar o log de cada transação com resultados (incluindo o JSON completo) na coleção `analyses`. A comunicação entre a API e o banco é feita de forma assíncrona utilizando o cliente e tratamentos do `httpx`.
- **Backend - Refinamento do Auth e Endpoint `/analyze`**: Substituída a leitura manual do cabeçalho `Authorization` pela dependência nativa do FastAPI `HTTPBearer`, corrigindo o bloqueio do Swagger UI ao testar a rota com tokens. Adicionado um `timeout` de 10s nas requisições do `httpx` para o PocketBase, melhoria na mensagem de limite excedido (403), injeção da data atual (`created`) nos logs de `analyses` e adicionado tratamento de inconsistência caso múltiplos registros de créditos sejam encontrados para o mesmo usuário.
- **Backend - Correção de Autenticação e Registros no PocketBase**: Alterado o endpoint de validação de token do PocketBase de `GET /api/collections/users/records/me` para `POST /api/collections/users/auth-refresh`, corrigindo o Erro 400. Adicionada lógica de criação automática de registros na coleção `credits` (concedendo 5 créditos iniciais) para novos usuários na primeira vez que acessam o endpoint, evitando o erro 404 de "Registro não encontrado".
- **Backend - Refinamento Matemático das Heurísticas Forenses**: Modificadas as fórmulas de `fake_score` em `backend/app/services/forense.py`. A nova distribuição de pesos agora privilegia o score analítico do ELA (40%) e a Transformada de Fourier (30%), garantindo detecção mais robusta em cenas chuvosas e escuras (baixa variação visual de brilho). Foi implementada também uma nova heurística compensatória ("Boost Artístico"): se uma imagem possui entropia alta (> 70) mas compressão paradoxalmente limpa (`ela_score` < 1.0) e tamanho de matriz grande (> 500.000px), a IA adiciona uma penalidade de detecção de +0.15 pontos (comum em geradores Midjourney/Flux de alta qualidade artística em dark fantasy). O limiar de classificação de "Provável IA" baixou de `>0.65` para `>0.45` em concordância com a nova curvatura matemática.
- **Backend - Correção de Falsos Positivos no FFT**: Identificado comportamento hiper-sensível no cálculo da Transformada de Fourier (FFT), que atribuía a pontuação máxima (`1.0`) para imagens reais. O divisor do cálculo `fft_score` foi ajustado de `20.0` para `100.0` para criar uma distribuição mais realista das frequências, impedindo que ruídos naturais fossem taxados como IA.
- **Backend - Rebalanceamento de Pesos (Forense)**: Após corrigir o FFT, os pesos finais do algoritmo foram redistribuídos em `backend/app/services/forense.py` para equilibrar a textura: `ela_weight` (35%), `fft_score` (35%), mantendo Entropia e Variância nos 15% restantes. Os limiares de classificação também subiram de `>0.45` para `>0.50` ("Provável IA") e `<0.30` para `<0.35` ("Provável real"). Nos testes, a mudança erradicou 100% dos falsos positivos e atingiu F1-Score ideal em imagens reais base.

## [0.2.0] - 2026-03-10

### Adicionado
- **Backend - Detecção de Recompressão JPEG**: Introduzida a verificação das Tabelas de Quantização (`img.info.get('quantization')`) no `forense.py` para imagens JPEG. O algoritmo agora aplica uma pequena gravidade na pontuação (`+0.05`) se detectar matrizes de compressão alteradas ou múltiplas, indicando manipulação via software ou trânsito por redes sociais.
- **Backend - Modelo ViT Local (HuggingFace)**: Instaladas as dependências `torch`, `torchvision` e `transformers`. Criado o serviço isolado `backend/app/services/ml_service.py` que faz o download e carrega o modelo especializado em DeepFake (`umm-maybe/AI-image-detector`) diretamente na CPU usando pipelines. O modelo é inicializado assincronamente apenas 1 vez usando o `lifespan` do FastAPI (`main.py`).

### Modificado
- **Backend - Fórmula Forense Híbrida (ML vs Estatística)**: Atualizada agressivamente a matemática principal do `fake_score`. A nova arquitetura agora acopla a predição da rede neural ViT (`ml_score`) na fórmula. Implementada uma **Arquitetura Condicional**: Se a IA tiver alta certeza (>60%), ela lidera o score final (peso 80%). No entanto, para evitar Falsos Negativos com geradores modernos (Flux) que enganam o ViT, o sistema avalia simultaneamente o `ela_score`. Caso o ELA detecte anomalia extrema (>= 1.0) discordando da IA, o script forense "desautoriza" a rede neural e vota 100% na fundação puramente estatística garantindo detecção de matriz.

## [0.3.0] - 2026-03-11

### Adicionado
- **Backend - Auto-Loader de Modelo (Preparação Fase 4)**: O `ml_service.py` agora possui uma rotina de fallback inteligente. Ele tenta priorizar o carregamento de uma engine customizada local na pasta `./meu_modelo_forense_v1`. Caso a pasta não exista (por exemplo, enquanto o treinamento no `train_model.py` ainda não terminou), ele continua usando o modelo raiz pré-treinado da Hugging Face de forma transparente, sem quebrar a API.
- **Backend - Extração de Metadados e Anti-Scrubbing**: Implementada a função `extract_metadata_flags` no `forense.py` usando `Image.getexif()` para procurar metadados de câmeras fotográficas físicas (Lente, ISO, Exposição). O algoritmo também varre ativamente as tags em busca de assinaturas C2PA ou de software gerador (Ex: "Midjourney", "DALL-E", "AI Generated"). A identificação positiva garante uma detecção de 99% Fraude bloqueando limpezas de scrubbing.
- **Backend - Filtro de Ruído PRNU (Photo-Response Non-Uniformity)**: Adicionada a biblioteca `scipy` as dependências (`requirements.txt`) para habilitar operações de alta-frequência. A nova função `analyze_noise_prnu` isola a matemática geométrica da imagem e calcula o resíduo do ruído escuro. Variâncias de ruído perfeitamente lisas (sem a imprevisibilidade do silício) adicionam pesos penalizantes para falsificações de IA.
- **Backend - Detecção de Matriz CFA (Color Filter Array)**: A nova verificação de artefatos de Demosaicing (câmera real) analisa gradientes e variação em blocos próximos 2x2. Gradientes lisos ausentes atestam descompressão perfeita gerada puramente via software neural, engatilhando a nova malha de segurança.
- **Backend - Refinamento Extremo Falsos Positivos**: A dependência híbrida de AI vs Transformada de Fourier foi recalibrada para remover a regra extrema do `fft_score` (>0.80) que pontuava erroneamente imagens fotográficas reais com alta densidade de frequências naturais e nítidas.

## [0.6.0] - 2026-03-14

### Adicionado
- **Backend - Short-Circuit Fast-Path Evaluator**: Nova arquitetura em `forense.py` que age como um funil de filtragem imediata. A lógica `extract_metadata_flags(img)` foi movida para ser a **Etapa 1** absoluta (Custo Algorítmico Quase Zero). Se a imagem contiver assinaturas C2PA, tags EXIF de software como "Midjourney/DALL-E" ou outras meta-tags de gerador, a função `analyze_image` sofre um *curto-circuito*: ela pára a execução instantaneamente e retorna o veredito "Provável IA" (99%), economizando 100% de processamento Numpy, FFT, ELA e a dispendiosa inferência do ViT ML. As etapas pesadas agora só ligam se a imagem passar incólume pela peneira barata.

---

## [0.5.0] - 2026-03-11

### Adicionado
- **Backend - Schema de Request Tipado**: Criado `backend/app/schemas/request.py` com a classe `AnalysisRequest` usando Pydantic `BaseModel`. O campo `image_base64` agora possui `max_length=10_000_000` (~7.5MB de imagem real), protegendo contra payloads abusivos que poderiam causar Out of Memory.
- **Backend - Schema de Response Tipado**: Criado `backend/app/schemas/response.py` com a classe `AnalysisResponse` documentando todos os campos da resposta com tipos, descrições e validações. O endpoint agora usa `response_model=AnalysisResponse` para gerar documentação Swagger precisa.
- **Backend - Serviço PocketBase Dedicado**: Criado `backend/app/services/pocketbase_service.py` centralizando toda a lógica de comunicação com o PocketBase: autenticação (`authenticate_user`), gerenciamento de créditos (`get_or_create_credits`, `deduct_credit`) e registro de análises (`save_analysis_log`). A lógica foi extraída do router que tinha 205 linhas de responsabilidades misturadas.
- **Backend - Limite de Dimensões de Imagem**: Adicionada constante `MAX_IMAGE_DIMENSION = 4096` no `forense.py`. Imagens com lado maior que 4096px são redimensionadas proporcionalmente com `Image.LANCZOS` antes da análise, evitando consumo excessivo de memória (uma imagem 8000x8000 = 192MB de RAM em array numpy).
- **Backend - POCKETBASE_URL no Config**: Adicionada variável `POCKETBASE_URL` (default `http://127.0.0.1:8090`) na classe `Settings` do `config.py`, substituindo o valor hardcoded no router.
- **Backend - CORS_ORIGINS no Config**: Adicionada variável `CORS_ORIGINS` (default `["http://localhost:5173", "http://localhost:3000"]`) na classe `Settings`, permitindo configuração via `.env`.

### Modificado
- **Backend - CORS Seguro**: Removido o wildcard `"*"` da lista de origens CORS em `main.py`. Agora as origens são lidas de `settings.CORS_ORIGINS`, protegendo contra requisições de origens não autorizadas.
- **Backend - Refatoração do Router `/analyze`**: O `analysis.py` foi reescrito de 205 para ~100 linhas. Toda lógica de PocketBase foi delegada ao novo `pocketbase_service.py`. O endpoint agora usa schemas tipados e `asyncio.to_thread()` para executar `analyze_image()` sem bloquear o event loop do FastAPI.
- **Backend - Event Loop Não-Bloqueante**: A chamada síncrona pesada `analyze_image()` (Pillow + Numpy + FFT + scipy + ML) agora é executada via `asyncio.to_thread()`, permitindo que o FastAPI continue atendendo outras requisições enquanto a análise roda em background.
- **Backend - Imports Otimizados no Forense**: Movidos `from scipy.ndimage import gaussian_filter` e `from .ml_service import predict_image_ai` para o topo do arquivo `forense.py`, eliminando overhead de importação em cada requisição.
- **Backend - Logging Padronizado**: Substituído `print()` por `logging.warning()` no registro de falhas de log do PocketBase, unificando o sistema de logging com o `ml_service.py`.
- **Backend - DEBUG Default**: Alterado `DEBUG: bool = True` para `DEBUG: bool = False` no `config.py` para evitar exposição acidental em produção.
- **Backend - Requirements Completo**: Atualizado `requirements.txt` adicionando `httpx==0.28.1`, `scipy==1.17.1`, `slowapi==0.1.9`, `torch==2.7.1` e `transformers==5.3.0` que estavam sendo usados mas não declarados.

### Removido
- **Backend - Arquivos Vazios**: Removidos 8 arquivos placeholder sem conteúdo: `core/rate_limiter.py`, `core/security.py`, `database.py`, `services/hive_client.py`, `services/illuminarty_client.py`, `services/pdf_generator.py`, `models/analysis.py`, `utils/image_processing.py`.

---

## [0.4.0] - 2026-03-11

### Adicionado
- **ML - Treinamento do Modelo ViT Customizado (Fase 4)**: Criado o script `train_model.py` usando Hugging Face Trainer API para fine-tuning do modelo `umm-maybe/AI-image-detector` com dataset de ~20GB de imagens locais. O treinamento rodou em 3 epochs na GPU (RTX 3050 via CUDA 11.8) em 1h45m, atingindo **97.87% de accuracy** no eval set. O modelo final foi salvo em `./meu_modelo_forense_v1` e é carregado automaticamente pelo `ml_service.py`.
- **ML - Auto-Loader GPU/CPU**: Instalada a versão CUDA do PyTorch (`torch-2.7.1+cu118`) substituindo a versão CPU-only, reduzindo o tempo de inferência de ~7.8s/it para ~1.1s/it.

### Modificado
- **Backend - Fórmula Anti-Overfitting (Fase 4)**: Reestruturada a fórmula híbrida em `forense.py` para combater overfitting do modelo treinado localmente. Três ajustes cirúrgicos: (1) **Soft Clamp** no `ml_score` limitado a 0.92 máximo para impedir que scores de 1.0 dominem; (2) **Validação Cruzada ML × ELA** — se o ML diz "IA" (>0.60) mas o ELA discorda (<0.55), a influência do ML é reduzida de 80% para 9% efetivo, priorizando a base estatística; (3) **Override Estatístico** mais sensível — limiar do ELA para override baixado de 1.0 para 0.80, capturando imagens IA que o ML não detecta.
- **Backend - Limiares de Classificação Recalibrados**: O limiar de "Provável IA" foi ajustado de >0.50 para >0.55, eliminando classificações marginais como falsos positivos.
- **ML - Avaliação do Modelo**: Resultados da bateria de 20 imagens de teste após ajustes: **Accuracy 95%**, Precision 91.7%, **Recall 100%** (zero falsos negativos), **F1-Score 0.957**. Comparado com o modelo original (70% accuracy, 45.5% recall, 0.625 F1).
