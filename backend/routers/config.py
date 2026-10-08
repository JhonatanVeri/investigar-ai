from fastapi import APIRouter
from pydantic import BaseModel
from backend.config import get_settings

router = APIRouter(tags=["config"])

class ConfigResponse(BaseModel):
    geminiKey: str
    groqKey: str

@router.get("/config", response_model=ConfigResponse)
async def get_config():
    s = get_settings()
    return ConfigResponse(geminiKey=s.gemini_api_key, groqKey=s.groq_api_key)
