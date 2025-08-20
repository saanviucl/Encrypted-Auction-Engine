from pydantic import BaseSettings

class Settings(BaseSettings):
    RISK_URL: str = "http://localhost:8010"   # risk service
    DATA_DIR: str = ".auction_data"
    MAX_BID: int = 1_000_000
    ALPHA_DEFAULT: float = 0.25
    PRO_MODE: str = "mvp"  # "mvp" or "tee"
    AUDITOR_URL: str = "http://localhost:8020"  # used when PRO_MODE='tee'

settings = Settings()
