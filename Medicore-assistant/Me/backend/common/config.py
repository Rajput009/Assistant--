from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    env: str = "local"
    log_level: str = "INFO"

    jwt_secret: str = "change-this-in-prod"
    jwt_alg: str = "HS256"

    postgres_user: str = "medicore"
    postgres_password: str = "medicore_pw"
    postgres_db: str = "medicore"
    postgres_host: str = "postgres"
    postgres_port: int = 5432

    redis_host: str = "redis"
    redis_port: int = 6379

    kafka_brokers: str = "kafka:9092"

    mongo_uri: str = "mongodb://mongo:27017"
    mongo_db: str = "medicore"

    fhir_base_url: str = "https://example-fhir-server/fhir"
    fhir_oauth_token_url: str = "https://example-fhir-server/oauth2/token"
    fhir_client_id: str = "replace-me"
    fhir_client_secret: str = "replace-me"

    otel_exporter_otlp_endpoint: str = "http://jaeger:4318"
    otel_service_namespace: str = "medicore"

    class Config:
        env_file = ".env"

settings = Settings()
