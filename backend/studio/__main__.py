"""Serveur seul, pour les essais : python -m studio (depuis backend/)."""
import uvicorn

from . import config

uvicorn.run("studio.app:app", host=config.HOST, port=config.PORT, access_log=False, log_level="warning")
