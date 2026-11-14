from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field

from app.controllers import auth_controller as controller
from app.security import Usuario, usuario_actual

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


class Registro(BaseModel):
    nombre: str = Field(min_length=2, max_length=100, examples=["Ana Pérez"])
    email: EmailStr = Field(examples=["ana@correo.com"])
    password: str = Field(min_length=8, max_length=128, examples=["una-clave-segura"])


class Login(BaseModel):
    email: EmailStr = Field(examples=["ana@correo.com"])
    password: str = Field(min_length=1, max_length=128)


@router.post("/register", status_code=201)
def registrar(datos: Registro):
    return controller.registrar(datos.model_dump())


@router.post("/login")
def login(datos: Login, request: Request):
    ip = request.client.host if request.client else "?"
    return controller.login(datos.email, datos.password, ip)


@router.get("/me")
def me(usuario: Usuario = Depends(usuario_actual)):
    return controller.perfil(usuario.id)
