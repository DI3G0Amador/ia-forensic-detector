import uuid
from fastapi import FastAPI
from contextlib import asynccontextmanager
from .services.ml_service import init_ml_model
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from .core.config import settings
from .core.exceptions import DomainError
from .core.error_handlers import (
    domain_error_handler,
    http_exception_handler,
    request_validation_exception_handler,
    unhandled_exception_handler,
)

# Import dos roteadores da aplicação
# Certifique-se de que os arquivos em app/routers/ possuem a variável 'router = APIRouter()'
from .routers.analysis import router as analysis_router, limiter
from .routers.report import router as report_router
from .routers.payments import router as payments_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inicializa o modelo de Machine Learning no startup
    init_ml_model()
    yield
    # Cleanup se necessário (modelos já morrem com o processo)

# Cria a instância principal do FastAPI com metadados para a documentação automatizada
app = FastAPI(
    title="Detector IA Forense",
    description="API para detecção de conteúdo gerado por IA (imagens e vídeos).",
    version="0.1.0",
    docs_url="/docs",  # Swagger UI
    redoc_url="/redoc", # ReDoc
    lifespan=lifespan
)

# Adicionando injetor do limiter na stack principal do FastAPI
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(FastAPIHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# Configuração do Middleware de CORS (origens definidas no .env / config.py)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuração de Headers de Segurança (HSTS, Anti-Sniffing, Anti-Clickjacking)
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        return response

app.add_middleware(SecurityHeadersMiddleware)

# Inclusão das rotas adicionais da API
app.include_router(analysis_router, prefix="/analysis", tags=["Análise"])
app.include_router(report_router, prefix="/report", tags=["Relatórios"])
app.include_router(payments_router, prefix="/payments", tags=["Pagamentos"])

# Endpoint raiz de boas-vindas e verificação de status (Health Check)
@app.get("/", tags=["Sistema"])
async def root() -> dict[str, str]:
    """
    Endpoint base para confirmar o funcionamento da API.
    """
    return {
        "message": "Bem-vindo ao Detector de IA Forense! Use /docs para ver a API."
    }

# Fim do arquivo (Comentário injetado para forçar Hot Reload do Uvicorn - Sprint 6)
