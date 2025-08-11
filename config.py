import os
class Config:
    SECRET_KEY=os.environ.get('SECRET_KEY','change-me-secret')
    SQLALCHEMY_DATABASE_URI=os.environ.get('DATABASE_URL','sqlite:///shop.db')
    SQLALCHEMY_TRACK_MODIFICATIONS=False
    APP_NAME='Строй‑магазин'
