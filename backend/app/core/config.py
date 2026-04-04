from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Classe de configurações globais da aplicação.

    Herdando de BaseSettings, o Pydantic automaticamente tenta ler as
    variáveis de ambiente correspondentes aos atributos da classe.
    """

    # Chave de API para o serviço Hive Moderation
    HIVE_API_KEY: str

    # Chave de API para o serviço Illuminarty
    ILLUMINARTY_API_KEY: str

    # Chave secreta geral para criptografia/assinaturas
    SECRET_KEY: str

    # Modo de depuração (debug) da API
    DEBUG: bool = False

    # Chave API do Groq (LLM fallback para o sistema de agentes CrewAI)
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # Chave API do Cerebras (LLM primário — 10x mais tokens/dia que Groq)
    CEREBRAS_API_KEY: str = ""
    CEREBRAS_MODEL: str = "llama-3.1-8b"

    # MediaPipe FaceLandmarker (anatomia ocular)
    MEDIAPIPE_FACE_MODEL_PATH: str = "models/face_landmarker.task"
    MEDIAPIPE_FACE_MODEL_URL: str = (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
        "face_landmarker/float16/latest/face_landmarker.task"
    )
    MEDIAPIPE_AUTO_DOWNLOAD_MODEL: bool = True

    # Porta em que a API vai rodar
    API_PORT: int = 8000

    # URL do PocketBase (banco de dados)
    POCKETBASE_URL: str = "http://127.0.0.1:8090"

    # Credenciais de Admin do PocketBase
    POCKETBASE_ADMIN_EMAIL: str
    POCKETBASE_ADMIN_PASSWORD: str

    # Gateway de Pagamentos Asaas
    ASAAS_API_KEY: str = ""
    ASAAS_BASE_URL: str = "https://sandbox.asaas.com/api/v3"
    ASAAS_WEBHOOK_TOKEN: str
    ASAAS_DEFAULT_CPF_CNPJ: str = ""

    # Origens permitidas para CORS (separadas por vírgula no .env)
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Configuração do comportamento do Pydantic Settings
    # - env_file=".env": diz de qual arquivo carregar as variáveis
    # - env_ignore_empty=True: ignora variáveis declaradas mas vazias no .env
    # - extra="ignore": permite variáveis extras no .env sem gerar erro
    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore"
    )


# Instância global das configurações.
# Apenas importe 'settings' nos demais arquivos para ter acesso a tudo já carregado.
settings = Settings()
