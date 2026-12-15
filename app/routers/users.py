from fastapi import APIRouter, Depends, Response, status

from app.core.dependencies import get_current_user, get_user_service
from app.schemas.user import DeleteAccountRequest, UserResponse, UsernameUpdateRequest
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
async def get_my_account(user: dict = Depends(get_current_user)):
    return UserResponse.from_document(user)


@router.patch("/me", response_model=UserResponse, summary="Update profile username")
@router.patch("/me/username", response_model=UserResponse, summary="Change username")
async def change_username(
    payload: UsernameUpdateRequest,
    user: dict = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    return UserResponse.from_document(await service.change_username(user, payload.username))


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_my_account(
    payload: DeleteAccountRequest,
    user: dict = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    """Requires the current password in the request body."""
    await service.delete_account(user, payload.password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
