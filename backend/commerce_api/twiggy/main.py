"""Twiggy Commerce API - Main FastAPI application."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from twiggy.api import auth, restaurants, cart
from twiggy.config import settings
from twiggy.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="Twiggy Commerce API",
    description="Food delivery commerce API for Twiggy Genie",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(auth.eval_router)
app.include_router(restaurants.router)
app.include_router(cart.router)


@app.get("/")
async def root():
    return {
        "name": "Twiggy Commerce API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}