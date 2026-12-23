import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

logger = logging.getLogger(__name__)


def check_ollama_health(base_url="http://localhost:11434", timeout=5):
    """Check if Ollama service is running and responsive.

    Returns True if Ollama is available, False otherwise.
    """
    import requests

    try:
        response = requests.get(
            f"{base_url}/api/tags",
            timeout=timeout
        )
        if response.status_code == 200:
            logger.info("Ollama service is healthy and responsive.")
            return True
        else:
            logger.warning(f"Ollama service responded with status {response.status_code}.")
            return False
    except requests.ConnectionError:
        logger.warning("Could not connect to Ollama service. Is it running?")
        return False
    except Exception as e:
        logger.warning(f"Ollama health check failed: {e}")
        return False


def check_ollama_model_available(model_name, base_url="http://localhost:11434"):
    """Check if a specific Ollama model is available.

    Returns True if the model is available, False otherwise.
    """
    import requests

    try:
        response = requests.get(
            f"{base_url}/api/tags",
            timeout=5
        )
        if response.status_code == 200:
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            if model_name in model_names:
                logger.info(f"Model '{model_name}' is available on Ollama.")
                return True
            else:
                logger.warning(f"Model '{model_name}' is not available. Available: {model_names}")
                return False
        return False
    except Exception as e:
        logger.warning(f"Could not check model availability: {e}")
        return False


def is_ollama_available(base_url="http://localhost:11434"):
    """Convenience function to check if Ollama is completely available."""
    return check_ollama_health(base_url)