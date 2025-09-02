"""
AMA CPT API Client Service
Handles integration with AMA CPT Developer API for code descriptors
"""
import os
import httpx
from typing import Dict, Optional
from app.config import get_settings

class AmaCptClient:
    """
    Client for AMA CPT Developer API
    
    This client handles authentication and requests to the AMA CPT API
    to retrieve official CPT code descriptors and metadata.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize AMA CPT client
        
        Args:
            api_key: AMA API key (will use environment variable if not provided)
        """
        settings = get_settings()
        self.api_key = api_key or settings.ama_api_key
        self.base_url = "https://api.ama-assn.org/cpt"  # Official AMA API URL
        self.timeout = 30.0
        
    async def get_descriptor(self, code: str) -> Dict[str, str]:
        """
        Retrieve CPT code descriptor from AMA API
        
        Args:
            code: CPT code to lookup
            
        Returns:
            Dictionary containing code descriptors and metadata
        """
        if not self.api_key or self.api_key == "your_ama_api_key":
            # Return structured placeholder when API key not configured
            return {
                "code": code,
                "short": f"Short descriptor for {code}",
                "long": f"Long descriptor for {code} - API key required for official descriptors",
                "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                "status": "placeholder",
                "error": "AMA API key not configured. Set AMA_API_KEY environment variable."
            }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Accept": "application/json",
                    "Content-Type": "application/json"
                }
                
                # Official AMA CPT API endpoint structure
                url = f"{self.base_url}/v1/codes/{code}"
                
                response = await client.get(url, headers=headers)
                
                if response.status_code == 200:
                    data = response.json()
                    return {
                        "code": code,
                        "short": data.get("short_descriptor", ""),
                        "long": data.get("long_descriptor", ""),
                        "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                        "status": "success"
                    }
                elif response.status_code == 404:
                    return {
                        "code": code,
                        "short": "",
                        "long": "",
                        "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                        "status": "not_found",
                        "error": "CPT code not found"
                    }
                elif response.status_code == 401:
                    return {
                        "code": code,
                        "short": "",
                        "long": "",
                        "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                        "status": "unauthorized",
                        "error": "Invalid API key or authentication failed"
                    }
                else:
                    return {
                        "code": code,
                        "short": "",
                        "long": "",
                        "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                        "status": "error",
                        "error": f"API request failed with status {response.status_code}"
                    }
                    
        except httpx.TimeoutException:
            return {
                "code": code,
                "short": "",
                "long": "",
                "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                "status": "timeout",
                "error": "API request timed out"
            }
        except Exception as e:
            return {
                "code": code,
                "short": "",
                "long": "",
                "copyright": "© AMA. CPT is a registered trademark of the AMA.",
                "status": "error",
                "error": f"Unexpected error: {str(e)}"
            }
    
    async def validate_code(self, code: str) -> bool:
        """
        Validate if a CPT code exists
        
        Args:
            code: CPT code to validate
            
        Returns:
            True if code exists, False otherwise
        """
        result = await self.get_descriptor(code)
        return result.get("status") == "success"
    
    async def batch_lookup(self, codes: list[str], max_concurrent: int = 5) -> Dict[str, Dict[str, str]]:
        """
        Lookup multiple CPT codes concurrently
        
        Args:
            codes: List of CPT codes to lookup
            max_concurrent: Maximum concurrent requests
            
        Returns:
            Dictionary mapping codes to their descriptors
        """
        import asyncio
        
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def lookup_with_semaphore(code: str) -> tuple[str, Dict[str, str]]:
            async with semaphore:
                result = await self.get_descriptor(code)
                return code, result
        
        tasks = [lookup_with_semaphore(code) for code in codes]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        lookup_results = {}
        for result in results:
            if isinstance(result, Exception):
                continue
            if isinstance(result, tuple) and len(result) == 2:
                code, descriptor = result
                lookup_results[code] = descriptor
        
        return lookup_results

# Global AMA client instance
ama_client = AmaCptClient()
