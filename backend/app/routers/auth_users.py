import asyncio
import random
import string
import uuid

import bcrypt
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.auth import create_access_token, verify_token
from app.config import settings
from app.database import (
    create_user,
    get_user_by_email,
    get_user_by_id,
    get_all_users,
    update_user_status,
    update_user_profile,
    admin_update_user,
    delete_user,
    log_activity,
    set_last_login,
    _display_name_from_email,
    get_users_detailed,
    create_reset_request,
    get_reset_requests,
    consume_reset_code,
    delete_reset_request,
)
from app.email_utils import send_approval_email, send_reset_code_email

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _hash_password(password: str) -> str:
    # rounds=10 instead of default 12: 4x faster (250ms vs 1s+), still very secure
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=10)).decode()


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


async def _hash_password_async(password: str) -> str:
    """Run bcrypt hash in a thread pool to avoid blocking the event loop."""
    return await asyncio.to_thread(_hash_password, password)


async def _verify_password_async(password: str, hashed: str) -> bool:
    """Run bcrypt verify in a thread pool to avoid blocking the event loop."""
    return await asyncio.to_thread(_verify_password, password, hashed)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _token_response(user: dict) -> dict:
    """Session payload returned by every way of logging in."""
    display_name = user.get("display_name") or _display_name_from_email(user["email"])
    token = create_access_token({
        "sub": user["id"],
        "email": user["email"],
        "display_name": display_name,
        "is_admin": user["is_admin"],
        "is_approved": True,
    })
    return {
        "access_token": token,
        "token_type": "bearer",
        "email": user["email"],
        "is_admin": user["is_admin"],
        "display_name": display_name,
    }


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


class UpdateProfileRequest(BaseModel):
    display_name: str | None = None
    current_password: str | None = None
    new_password: str | None = None


class AdminEditUserRequest(BaseModel):
    email: str | None = None
    display_name: str | None = None
    new_password: str | None = None


class ResetRequestRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    code: str
    new_password: str


@router.post("/register")
async def register(req: RegisterRequest):
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Le mot de passe doit contenir au moins 6 caractères.")

    email = _normalize_email(req.email)
    existing = await get_user_by_email(email)
    if existing:
        raise HTTPException(status_code=400, detail="Cet email est déjà utilisé.")

    is_admin = bool(settings.admin_email and email == settings.admin_email.lower())
    is_approved = True  # tous les nouveaux comptes sont auto-approuvés

    # Use provided display_name or auto-generate from email
    display_name = req.display_name.strip() or _display_name_from_email(email)

    user_id = str(uuid.uuid4())
    password_hash = await _hash_password_async(req.password)
    await create_user(user_id, email, password_hash, is_approved, is_admin, display_name)

    await log_activity(email, "register")

    return _token_response({"id": user_id, "email": email, "is_admin": is_admin, "display_name": display_name})


@router.post("/login")
async def login(req: LoginRequest):
    user = await get_user_by_email(_normalize_email(req.email))
    if not user or not await _verify_password_async(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect.")

    if not user["is_approved"]:
        raise HTTPException(status_code=403, detail="Votre compte est en attente d'approbation par l'administrateur.")

    # Run both DB writes in parallel — they are independent
    await asyncio.gather(
        log_activity(user["email"], "login"),
        set_last_login(user["email"]),
    )
    return _token_response(user)


@router.post("/refresh")
async def refresh(current_user: dict = Depends(verify_token)):
    """Exchange a still-valid token for a fresh one, so active users are never logged out."""
    user = await get_user_by_id(current_user["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="Compte introuvable. Veuillez vous reconnecter.")
    if not user["is_approved"]:
        raise HTTPException(status_code=403, detail="Votre compte est en attente d'approbation par l'administrateur.")
    return _token_response(user)


@router.get("/me")
async def me(current_user: dict = Depends(verify_token)):
    return {
        "email": current_user.get("email"),
        "display_name": current_user.get("display_name", ""),
        "is_admin": current_user.get("is_admin", False),
    }


@router.patch("/profile")
async def update_profile(req: UpdateProfileRequest, current_user: dict = Depends(verify_token)):
    """Update the current user's display_name and/or password."""
    user = await get_user_by_id(current_user["sub"])
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")

    new_display_name: str | None = None
    new_password_hash: str | None = None

    if req.display_name is not None:
        stripped = req.display_name.strip()
        if stripped:
            new_display_name = stripped

    if req.new_password:
        if not req.current_password:
            raise HTTPException(status_code=400, detail="Mot de passe actuel requis.")
        if not await _verify_password_async(req.current_password, user["password_hash"]):
            raise HTTPException(status_code=400, detail="Mot de passe actuel incorrect.")
        if len(req.new_password) < 6:
            raise HTTPException(status_code=400, detail="Le nouveau mot de passe doit contenir au moins 6 caractères.")
        new_password_hash = await _hash_password_async(req.new_password)

    if new_display_name is None and new_password_hash is None:
        raise HTTPException(status_code=400, detail="Aucune modification à effectuer.")

    await update_user_profile(current_user["sub"], display_name=new_display_name, password_hash=new_password_hash)
    return {
        "status": "updated",
        "display_name": new_display_name or user["display_name"],
    }


# ── Admin endpoints ────────────────────────────────────────────────────────────

def _require_admin(current_user: dict = Depends(verify_token)) -> dict:
    if not current_user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Accès réservé à l'administrateur.")
    return current_user


@router.get("/users")
async def list_users(current_user: dict = Depends(_require_admin)):
    users = await get_all_users()
    return users


@router.get("/users/detailed")
async def list_users_detailed(current_user: dict = Depends(_require_admin)):
    """Return all users with full stats: action counts, last_login, etc."""
    return await get_users_detailed()


@router.patch("/users/{user_id}/approve")
async def approve_user(user_id: str, current_user: dict = Depends(_require_admin)):
    await update_user_status(user_id, is_approved=True)
    user = await get_user_by_id(user_id)
    if user:
        await send_approval_email(
            to_email=user["email"],
            display_name=user.get("display_name") or _display_name_from_email(user["email"]),
        )
    return {"status": "approved"}


@router.patch("/users/{user_id}/reject")
async def reject_user(user_id: str, current_user: dict = Depends(_require_admin)):
    await update_user_status(user_id, is_approved=False)
    return {"status": "rejected"}


@router.patch("/users/{user_id}/promote")
async def promote_user(user_id: str, current_user: dict = Depends(_require_admin)):
    await update_user_status(user_id, is_admin=True, is_approved=True)
    return {"status": "promoted"}


@router.patch("/users/{user_id}/demote")
async def demote_user(user_id: str, current_user: dict = Depends(_require_admin)):
    if current_user.get("sub") == user_id:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas vous retirer vous-même le rôle d'admin.")
    await update_user_status(user_id, is_admin=False)
    return {"status": "demoted"}


@router.patch("/users/{user_id}/edit")
async def edit_user(user_id: str, req: AdminEditUserRequest, current_user: dict = Depends(_require_admin)):
    """Admin: update email, display_name, and/or password for any user."""
    user = await get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")

    new_email: str | None = None
    new_display_name: str | None = None
    new_password_hash: str | None = None

    if req.email is not None:
        stripped_email = req.email.strip().lower()
        if stripped_email and stripped_email != user["email"]:
            existing = await get_user_by_email(stripped_email)
            if existing and existing["id"] != user_id:
                raise HTTPException(status_code=400, detail="Cet email est déjà utilisé par un autre compte.")
            new_email = stripped_email

    if req.display_name is not None:
        stripped_name = req.display_name.strip()
        if stripped_name and stripped_name != user["display_name"]:
            new_display_name = stripped_name

    if req.new_password:
        if len(req.new_password) < 6:
            raise HTTPException(status_code=400, detail="Le mot de passe doit contenir au moins 6 caractères.")
        new_password_hash = await _hash_password_async(req.new_password)

    if new_email is None and new_display_name is None and new_password_hash is None:
        raise HTTPException(status_code=400, detail="Aucune modification à effectuer.")

    await admin_update_user(user_id, email=new_email, display_name=new_display_name, password_hash=new_password_hash)
    return {"status": "updated"}


@router.delete("/users/{user_id}")
async def remove_user(user_id: str, current_user: dict = Depends(_require_admin)):
    if current_user.get("sub") == user_id:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas supprimer votre propre compte depuis l'admin.")
    await delete_user(user_id)
    return {"status": "deleted"}


# ── Password reset endpoints ───────────────────────────────────────────────────

@router.post("/request-reset")
async def request_reset(req: ResetRequestRequest):
    """Create a password reset request and send the code by email."""
    email = _normalize_email(req.email)
    user = await get_user_by_email(email)
    if user:
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        await create_reset_request(email, code)
        display_name = user.get("display_name") or _display_name_from_email(user["email"])
        # Send code by email (silently skipped if SMTP not configured — code still visible in admin)
        await send_reset_code_email(email, display_name, code)
    return {"status": "ok"}


@router.post("/reset-password")
async def reset_password_endpoint(req: ResetPasswordRequest):
    """Validate a reset code and update the user's password."""
    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail="Le mot de passe doit contenir au moins 6 caractères.")
    email = _normalize_email(req.email)
    valid = await consume_reset_code(email, req.code.strip().upper())
    if not valid:
        raise HTTPException(status_code=400, detail="Code invalide ou expiré. Refaites une demande.")
    user = await get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")
    new_hash = await _hash_password_async(req.new_password)
    await update_user_profile(user["id"], password_hash=new_hash)
    return {"status": "ok", "message": "Mot de passe réinitialisé avec succès."}


@router.get("/reset-requests")
async def list_reset_requests(current_user: dict = Depends(_require_admin)):
    """Admin: list all pending password reset requests with their codes."""
    return await get_reset_requests()


@router.delete("/reset-requests/{reset_id}")
async def clear_reset_request(reset_id: str, current_user: dict = Depends(_require_admin)):
    """Admin: delete a password reset request."""
    await delete_reset_request(reset_id)
    return {"status": "deleted"}


# ── Google OAuth endpoint ──────────────────────────────────────────────────────

import httpx as _httpx
import os as _os

class GoogleAuthRequest(BaseModel):
    credential: str  # Google ID token returned by @react-oauth/google


@router.post("/google")
async def google_auth(req: GoogleAuthRequest):
    """Verify a Google ID token and return a JWT for our app."""
    # Call Google's tokeninfo endpoint to verify the token
    try:
        async with _httpx.AsyncClient(timeout=10) as client:
            r = await client.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": req.credential})
    except _httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Google ne répond pas. Réessayez dans quelques secondes.")

    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Token Google invalide.")

    token_data = r.json()

    # Verify audience matches our client ID (if configured)
    client_id = settings.google_client_id
    if client_id and token_data.get("aud") != client_id:
        raise HTTPException(status_code=401, detail="Token Google invalide (audience incorrecte).")

    if token_data.get("email_verified") != "true":
        raise HTTPException(status_code=401, detail="Email Google non vérifié.")

    email = token_data.get("email", "").lower()
    if not email:
        raise HTTPException(status_code=401, detail="Email introuvable dans le token Google.")

    google_name = token_data.get("name") or token_data.get("given_name") or _display_name_from_email(email)

    # Find or create user
    user = await get_user_by_email(email)
    if not user:
        # New user via Google — create with random password hash (can't login with password)
        user_id = str(uuid.uuid4())
        random_pw = "".join(random.choices(string.ascii_letters + string.digits, k=32))
        password_hash = await _hash_password_async(random_pw)
        is_admin = bool(settings.admin_email and email == settings.admin_email.lower())
        await create_user(user_id, email, password_hash, True, is_admin, google_name)
        await log_activity(email, "register")
        user = await get_user_by_email(email)

    if not user["is_approved"]:
        raise HTTPException(status_code=403, detail="Votre compte est en attente d'approbation.")

    # Update last login
    await asyncio.gather(
        log_activity(email, "login"),
        set_last_login(email),
    )

    return _token_response({**user, "display_name": user.get("display_name") or google_name})
