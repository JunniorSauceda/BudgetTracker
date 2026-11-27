import os
from strands.models.bedrock import BedrockModel

# En producción (agentcore deploy) se usa el inference profile global.
# En local (agentcore dev) se usa el perfil regional us.*, que no requiere
# configuración adicional y funciona con las credenciales del entorno.
_DEFAULT_MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"


def load_model() -> BedrockModel:
    """Get Bedrock model client using IAM credentials."""
    model_id = os.environ.get("BEDROCK_MODEL_ID", _DEFAULT_MODEL)
    return BedrockModel(model_id=model_id)
