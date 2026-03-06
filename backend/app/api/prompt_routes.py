import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List

router = APIRouter(prefix="/api/prompts", tags=["prompts"])

PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")

class PromptData(BaseModel):
    content: str

@router.get("/", response_model=List[str])
async def list_prompts():
    """Returns a list of all available prompt template names (without extension)"""
    if not os.path.exists(PROMPTS_DIR):
        return []
    
    prompts = []
    for f in os.listdir(PROMPTS_DIR):
        if f.endswith(".md"):
            prompts.append(f.replace(".md", ""))
            
    return prompts

@router.get("/{prompt_name}")
async def get_prompt(prompt_name: str):
    """Returns the Markdown content of a specific prompt template"""
    filepath = os.path.join(PROMPTS_DIR, f"{prompt_name}.md")
    
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Prompt template not found")
        
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
        
    return {"name": prompt_name, "content": content}

@router.post("/{prompt_name}")
async def update_prompt(prompt_name: str, payload: PromptData):
    """Overwrites the content of a specific prompt template"""
    filepath = os.path.join(PROMPTS_DIR, f"{prompt_name}.md")
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(payload.content)
        
    return {"status": "success", "message": f"Prompt '{prompt_name}' updated successfully."}
