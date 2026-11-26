"""Integration test delle route FastAPI.

Le route vengono esercitate tramite TestClient con l'applicazione reale
(router, dipendenze, validazione, gestione errori). Solo i moduli backend
vengono sostituiti: nessuna connessione a Redis o EHRBase.
"""
