from fastapi import APIRouter
from pydantic import BaseModel
from backend.config import get_settings

router = APIRouter(tags=["config"])

class ConfigResponse(BaseModel):
    gemini: bool
    groq: bool

@router.get("/config", response_model=ConfigResponse)
async def get_config():
    s = get_settings()
    return ConfigResponse(gemini=bool(s.gemini_api_key), groq=bool(s.groq_api_key))
