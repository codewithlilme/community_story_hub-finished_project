from fastapi import APIRouter, Depends, status

from app.core.dependencies import AuthContext, get_auth_context, get_auth_service
from app.core.rate_limit import limit_auth_requests
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResendVerificationRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_auth_requests)], summary="Create an account")
async def register(payload: RegisterRequest, service: AuthService = Depends(get_auth_service)):
    user = await service.register(
        email=payload.email, username=payload.username, password=payload.password
    )
    return UserResponse.from_document(user)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(limit_auth_requests)], summary="Authenticate using email or username")
async def login(payload: LoginRequest, service: AuthService = Depends(get_auth_service)):
    token, refresh_token, expires_in = await service.login(
        email=str(payload.email) if payload.email else None,
        username=payload.username,
        password=payload.password,
    )
    return TokenResponse(access_token=token, refresh_token=refresh_token, expires_in=expires_in)


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(limit_auth_requests)], summary="Rotate refresh token")
async def refresh(payload: RefreshRequest, service: AuthService = Depends(get_auth_service)):
    token, refresh_token, expires_in = await service.refresh(payload.refresh_token)
    return TokenResponse(access_token=token, refresh_token=refresh_token, expires_in=expires_in)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    ctx: AuthContext = Depends(get_auth_context),
    service: AuthService = Depends(get_auth_service),
):
    await service.logout(ctx.session_id)
    return MessageResponse(message="Logged out successfully.")


@router.post("/verify-email", response_model=MessageResponse, dependencies=[Depends(limit_auth_requests)])
async def verify_email(payload: VerifyEmailRequest, service: AuthService = Depends(get_auth_service)):
    await service.verify_email(payload.token)
    return MessageResponse(message="Email verified successfully.")


@router.post(
    "/resend-verification", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(limit_auth_requests)],
)
async def resend_verification(
    payload: ResendVerificationRequest, service: AuthService = Depends(get_auth_service)
):
    await service.resend_verification(payload.email)
    return MessageResponse(
        message="If an unverified account exists for that email, a new verification link has been sent."
    )
