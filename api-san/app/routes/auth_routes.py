from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field

from app.controllers import auth_controller as controller
from app.security import Usuario, usuario_actual

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


class Registro(BaseModel):
    nombre: str = Field(min_length=2, max_length=100, examples=["Ana Pérez"])
    email: EmailStr = Field(examples=["ana@correo.com"])
    password: str = Field(min_length=8, max_length=128, examples=["una-clave-segura"])


class RegistroFundacion(BaseModel):
    nombre: str = Field(min_length=2, max_length=100, examples=["Fundación Manos Unidas"])
    correo: EmailStr = Field(examples=["contacto@manosunidas.org"])
    password: str = Field(min_length=8, max_length=128, examples=["una-clave-segura"])
    descripcion: str = Field(min_length=10, max_length=500, examples=["Apoyamos a niños con refuerzo escolar."])
    contacto: str = Field(min_length=3, max_length=60, examples=["3001234567"])
    ubicacion: str = Field(min_length=2, max_length=150, examples=["Cartagena, Bolívar"])


class Login(BaseModel):
    email: EmailStr = Field(examples=["ana@correo.com"])
    password: str = Field(min_length=1, max_length=128)


@router.post("/register", status_code=201)
def registrar(datos: Registro):
    return controller.registrar(datos.model_dump())


@router.post("/register-fundacion", status_code=201)
def registrar_fundacion(datos: RegistroFundacion):
    """Solicita el alta de una fundación: queda PENDIENTE hasta que un administrador la apruebe. No devuelve token."""
    return controller.registrar_fundacion(datos.model_dump())


@router.post("/login")
def login(datos: Login, request: Request):
    ip = request.client.host if request.client else "?"
    return controller.login(datos.email, datos.password, ip)


@router.get("/me")
def me(usuario: Usuario = Depends(usuario_actual)):
    return controller.perfil(usuario.id)
