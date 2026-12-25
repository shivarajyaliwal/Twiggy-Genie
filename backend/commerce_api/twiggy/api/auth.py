"""Authentication API routes."""

import uuid
from typing import Dict, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.exc import IntegrityError

from twiggy.database import get_db
from twiggy.models import DietType
from twiggy.auth import (
    authenticate_user,
    create_access_token,
    create_eval_token,
    create_user,
    get_current_user,
    get_password_hash,
    get_user_by_email,
)
from twiggy.schemas import (
    EvalTokenRequest,
    EvalTokenResponse,
    Token,
    UserCreate,
    UserResponse,
)

# Approximate city center coordinates matching the seeded dataset
CITY_DEFAULT_COORDS: Dict[str, Tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def get_default_coords_for_city(city: str | None) -> Tuple[float, float]:
    if city:
        coords = CITY_DEFAULT_COORDS.get(city.strip().lower())
        if coords:
            return coords
    return CITY_DEFAULT_COORDS["bengaluru"]


router = APIRouter(prefix="/api/auth", tags=["auth"])
eval_router = APIRouter(prefix="/api", tags=["eval"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user_dependency(token: str = Depends(oauth2_scheme)):
    async with get_db() as session:
        user = await get_current_user(session, token)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(user_data: UserCreate):
    try:
        diet = DietType(user_data.diet.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid diet: {user_data.diet}")

    async with get_db() as session:
        existing = await get_user_by_email(session, user_data.email)
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")

        user_dict = user_data.model_dump()
        user_dict["hashed_password"] = get_password_hash(user_dict.pop("password"))
        user_dict["diet"] = diet
        user_dict["allergens"] = [a.strip().lower() for a in user_dict.get("allergens", []) if a.strip()]

        if user_dict.get("lat") is None or user_dict.get("lng") is None:
            lat, lng = get_default_coords_for_city(user_dict.get("city"))
            user_dict["lat"] = lat
            user_dict["lng"] = lng

        user = await create_user(session, user_dict)
    return user


@router.post("/login", response_model=Token)
async def login(request: Request):
    """Support both JSON ({email, password}) and OAuth2 form ({username, password}) login."""
    content_type = request.headers.get("content-type", "")
    email = None
    password = None

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")
        email = body.get("email") or body.get("username")
        password = body.get("password")
    else:
        form = await request.form()
        email = form.get("username") or form.get("email")
        password = form.get("password")

    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email and password are required",
        )

    async with get_db() as session:
        user = await authenticate_user(session, str(email), str(password))
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        access_token = create_access_token(data={"sub": user.id})
    return {"access_token": access_token, "token_type": "bearer"}


async def _create_or_update_eval_token(request: EvalTokenRequest) -> dict:
    """Create a fresh isolated test user with the requested profile and return a bearer token."""
    try:
        diet = DietType(request.diet.strip().lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid diet: {request.diet}")

    allergens = sorted({a.strip().lower() for a in request.allergens if a.strip()})
    city_slug = request.city.strip().lower().replace(" ", "_")
    email = f"eval_{diet.value}_{city_slug}_{uuid.uuid4().hex[:12]}@example.com"

    default_lat, default_lng = get_default_coords_for_city(request.city)
    lat = request.lat if request.lat is not None else default_lat
    lng = request.lng if request.lng is not None else default_lng

    user_data = {
        "email": email,
        "hashed_password": get_password_hash("eval_password"),
        "name": f"Eval User ({diet.value})",
        "address": request.address or f"{request.city} City Center",
        "city": request.city,
        "lat": lat,
        "lng": lng,
        "diet": diet,
        "allergens": allergens,
        "budget": request.budget,
    }

    async with get_db() as session:
        user = await create_user(session, user_data)
        token = create_eval_token(user)
    return {"token": token}


@router.post("/eval/token", response_model=EvalTokenResponse)
async def create_eval_token_endpoint(request: EvalTokenRequest):
    """Create a test user with profile and return a long-lived token for eval/testing."""
    return await _create_or_update_eval_token(request)


@eval_router.post("/eval/token", response_model=EvalTokenResponse)
async def create_eval_token_alias(request: EvalTokenRequest):
    """Alias for /api/auth/eval/token as documented in README."""
    return await _create_or_update_eval_token(request)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user=Depends(get_current_user_dependency)):
    return current_user
