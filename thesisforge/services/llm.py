"""
LLM service for text generation using OpenRouter or Groq
"""

from typing import List, Optional, Dict, Any
import httpx
import json

from ..config import get_settings


class LLMService:
    """
    Service for LLM text generation.
    Supports OpenRouter and Groq APIs.
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.provider = self.settings.llm_provider
        self.model = self.settings.llm_model
        
        # API endpoints
        self.openrouter_url = "https://openrouter.ai/api/v1/chat/completions"
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
    
    @property
    def api_key(self) -> str:
        """Get the appropriate API key based on provider"""
        if self.provider == "groq":
            key = self.settings.groq_api_key
            if not key:
                raise ValueError("GROQ_API_KEY not set")
            return key
        else:  # openrouter
            key = self.settings.openrouter_api_key
            if not key:
                raise ValueError("OPENROUTER_API_KEY not set")
            return key
    
    @property
    def api_url(self) -> str:
        """Get the API URL based on provider"""
        return self.groq_url if self.provider == "groq" else self.openrouter_url
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        stop: Optional[List[str]] = None
    ) -> str:
        """
        Generate text using the configured LLM.
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            stop: Optional stop sequences
            
        Returns:
            Generated text
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "https://thesisforge.local"
            headers["X-Title"] = "ThesisForge"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        
        if stop:
            payload["stop"] = stop
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                self.api_url,
                headers=headers,
                json=payload
            )
            
            # Better error handling
            if response.status_code != 200:
                error_text = response.text
                print(f"[LLM ERROR] Status: {response.status_code}")
                print(f"[LLM ERROR] Response: {error_text[:500]}")
                response.raise_for_status()
            
            data = response.json()
        
        return data["choices"][0]["message"]["content"]
    
    async def generate_structured(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.3
    ) -> Dict[str, Any]:
        """
        Generate structured JSON output.
        
        Args:
            prompt: User prompt (should request JSON output)
            system_prompt: Optional system prompt
            max_tokens: Maximum tokens
            temperature: Lower for more consistent JSON
            
        Returns:
            Parsed JSON dict
        """
        # Add JSON instruction to system prompt
        json_system = (system_prompt or "") + "\n\nYou must respond with valid JSON only. No markdown, no explanations."
        
        response = await self.generate(
            prompt=prompt,
            system_prompt=json_system,
            max_tokens=max_tokens,
            temperature=temperature
        )
        
        # Clean up response (remove markdown code blocks if present)
        response = response.strip()
        if response.startswith("```"):
            lines = response.split('\n')
            response = '\n'.join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        
        return json.loads(response)
    
    def generate_sync(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7
    ) -> str:
        """
        Synchronous version of generate for non-async contexts.
        """
        import asyncio
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        return loop.run_until_complete(
            self.generate(prompt, system_prompt, max_tokens, temperature)
        )


class MockLLMService:
    """
    Mock LLM service for testing without API access.
    Returns template responses.
    """
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        stop: Optional[List[str]] = None
    ) -> str:
        """Return mock response"""
        # Check if this looks like a planning request
        if "plan" in prompt.lower() or "task" in prompt.lower():
            return self._mock_plan_response()
        
        # Check if this looks like a writing request
        if "write" in prompt.lower() or "section" in prompt.lower():
            return self._mock_writing_response()
        
        # Generic response
        return "This is a mock LLM response. Configure API keys for real generation."
    
    async def generate_structured(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.3
    ) -> Dict[str, Any]:
        """Return mock structured response"""
        if "plan" in prompt.lower():
            return {
                "task_id": "mock_task_001",
                "section_name": "Literature Review",
                "chapter": 2,
                "retrieval_keywords": ["RAG", "retrieval augmented generation", "academic writing"],
                "required_sources_min": 5,
                "verification_rules": {"min_similarity": 0.75}
            }
        
        return {"status": "mock", "message": "Configure API keys for real generation"}
    
    def generate_sync(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7
    ) -> str:
        """Sync version of mock generate"""
        import asyncio
        return asyncio.get_event_loop().run_until_complete(
            self.generate(prompt, system_prompt, max_tokens, temperature)
        )
    
    def _mock_plan_response(self) -> str:
        return json.dumps({
            "task_id": "mock_task_001",
            "section_name": "Literature Review",
            "chapter": 2,
            "retrieval_keywords": ["RAG", "retrieval augmented generation"],
            "required_sources_min": 5
        })
    
    def _mock_writing_response(self) -> str:
        return """Retrieval-Augmented Generation (RAG) represents a paradigm shift in how 
        language models access and utilize external knowledge (Lewis et al., 2020, chunk_001). 
        This approach combines the generative capabilities of large language models with 
        the precision of information retrieval systems."""


def get_llm_service(use_mock: bool = False) -> LLMService:
    """
    Get LLM service instance.
    
    Args:
        use_mock: If True, return mock service for testing
    """
    settings = get_settings()
    
    if use_mock:
        return MockLLMService()
    
    # Check if we have valid API keys
    has_openrouter = bool(settings.openrouter_api_key)
    has_groq = bool(settings.groq_api_key)
    
    if not has_openrouter and not has_groq:
        return MockLLMService()
    
    return LLMService()
