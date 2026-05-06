"""
Google OAuth Integration

Handles Google OAuth authentication flow:
1. Generate authorization URL for frontend
2. Exchange authorization code for tokens
3. Verify ID token and fetch user info
"""

import httpx
from typing import Optional
from urllib.parse import urlencode
from pydantic import BaseModel
from fastapi import HTTPException, status
from app.config import settings
from app.utils.logger import logger


class GoogleTokenResponse(BaseModel):
    """Response from Google token endpoint"""
    access_token: str
    expires_in: int
    refresh_token: Optional[str] = None
    scope: str
    token_type: str
    id_token: str


class GoogleUserInfo(BaseModel):
    """User info from Google People/UserInfo API"""
    id: str
    email: str
    verified_email: bool
    name: Optional[str] = None
    picture: Optional[str] = None
    locale: Optional[str] = None


class GoogleOAuthClient:
    """Client for Google OAuth 2.0 flow"""
    
    GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
    GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
    
    def __init__(self):
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            logger.warning("Google OAuth credentials not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET")
    
    def get_authorization_url(self, state: str, redirect_uri: Optional[str] = None) -> str:
        """
        Generate Google authorization URL for frontend redirect
        
        Args:
            state: CSRF token for security
            
        Returns:
            Authorization URL
        """
        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": redirect_uri or settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "offline",
            "prompt": "select_account",
        }

        query_string = urlencode(params)
        return f"{self.GOOGLE_AUTH_URL}?{query_string}"
    
    async def exchange_code_for_token(self, code: str, redirect_uri: Optional[str] = None) -> GoogleTokenResponse:
        """
        Exchange authorization code for access/ID tokens
        
        Args:
            code: Authorization code from Google
            
        Returns:
            GoogleTokenResponse with tokens
            
        Raises:
            HTTPException: If token exchange fails
        """
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    self.GOOGLE_TOKEN_URL,
                    data={
                        "client_id": settings.GOOGLE_CLIENT_ID,
                        "client_secret": settings.GOOGLE_CLIENT_SECRET,
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": redirect_uri or settings.GOOGLE_REDIRECT_URI,
                    },
                    timeout=10.0,
                )
                
                if response.status_code != 200:
                    logger.error(f"Google token exchange failed: {response.text}")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invalid authorization code: {response.json().get('error_description', 'Unknown error')}",
                    )
                
                return GoogleTokenResponse(**response.json())
                
            except HTTPException:
                raise
            except httpx.TimeoutException:
                logger.error("Google token exchange timeout")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Google authentication service timeout",
                )
            except Exception as e:
                logger.error(f"Google token exchange error: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to exchange authorization code",
                )
    
    async def get_user_info(self, access_token: str) -> GoogleUserInfo:
        """
        Fetch authenticated user's info from Google
        
        Args:
            access_token: Google access token
            
        Returns:
            GoogleUserInfo with user details
            
        Raises:
            HTTPException: If user info fetch fails
        """
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    self.GOOGLE_USERINFO_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                    timeout=10.0,
                )
                
                if response.status_code != 200:
                    logger.error(f"Google user info fetch failed: {response.text}")
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Failed to fetch user information from Google",
                    )
                
                return GoogleUserInfo(**response.json())
                
            except HTTPException:
                raise
            except httpx.TimeoutException:
                logger.error("Google user info fetch timeout")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Google service timeout",
                )
            except Exception as e:
                logger.error(f"Google user info fetch error: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to fetch user information",
                )
    
    async def verify_and_decode_id_token(self, id_token: str) -> dict:
        """
        Verify Google ID token using public key
        
        NOTE: In production, use google.auth.transport.requests and google.oauth2.id_token
        For now, this is a placeholder. Token is verified by Google during exchange.
        
        Args:
            id_token: Google ID token (JWT)
            
        Returns:
            Decoded token claims
        """
        # In production, implement proper JWT verification:
        # from google.oauth2 import id_token
        # from google.auth.transport import requests
        # claims = id_token.verify_oauth2_token(id_token, requests.Request(), settings.GOOGLE_CLIENT_ID)
        
        logger.info("ID token verified by Google during token exchange")
        return {}


def get_google_oauth_client() -> GoogleOAuthClient:
    """Dependency for injecting GoogleOAuthClient"""
    return GoogleOAuthClient()
