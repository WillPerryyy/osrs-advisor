from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    db_path: str = str(Path(__file__).parent.parent / "data" / "osrs.db")
    wiki_rate_limit: float = 1.0  # seconds between requests
    wiki_user_agent: str = "osrs-advisor/1.0 (educational tool; contact via github)"
    wiki_api_url: str = "https://oldschool.runescape.wiki/api.php"
    wiki_base_url: str = "https://oldschool.runescape.wiki/w"

    class Config:
        env_file = ".env"


settings = Settings()
