"""Authentication API routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.database import get_session
from twiggy.auth import (
    authenticate_user,
    create_access_token,
    create_eval_token,
    create_user,
    get_current_user,
    get_password_hash,
)
from twiggy.schemas import (
    EvalTokenRequest,
    EvalTokenResponse,
    Token,
    UserCreate,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user_dependency(
    token: str = Depends(oauth2_scheme), session: AsyncSession = Depends(get_session)
):
    user = await get_current_user(session, token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(user_data: UserCreate, session: AsyncSession = Depends(get_session)):
    existing = await authenticate_user(session, user_data.email, "dummy")
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_password = get_password_hash(user_data.password)
    user_dict = user_data.model_dump()
    user_dict["hashed_password"] = hashed_password
    del user_dict["password"]

    user = await create_user(session, user_dict)
    return user


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), session: AsyncSession = Depends(get_session)):
    user = await authenticate_user(session, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.id})
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/eval/token", response_model=EvalTokenResponse)
async def create_eval_token_endpoint(request: EvalTokenRequest, session: AsyncSession = Depends(get_session)):
    """Create a test user with profile and return a long-lived token for eval/testing."""
    from twiggy.models import DietType

    # Validate diet
    try:
        diet = DietType(request.diet)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid diet: {request.diet}")

    # Create user
    user_data = {
        "email": f"eval_{diet.value}_{request.city}_{request.budget}@twiggy.test",
        "hashed_password": get_password_hash("eval_password"),
        "name": f"Eval User ({diet.value})",
        "city": request.city,
        "diet": diet,
        "allergens": request.allergens,
        "budget": request.budget,
    }

    user = await create_user(session, user_data)
    token = create_eval_token(user)
    return {"token": token}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user=Depends(get_current_user_dependency)):
    return current_user