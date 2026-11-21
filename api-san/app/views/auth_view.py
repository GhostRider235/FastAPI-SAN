from app.models.comun import numero


def usuario_view(usuario):
    return {
        "id": str(usuario["_id"]),
        "nombre": usuario.get("nombre"),
        "email": usuario.get("email"),
        "rol": usuario.get("rol"),
        "fundacionId": usuario.get("fundacionId"),
        "saldo": numero(usuario["saldo"]) if "saldo" in usuario else None,
    }


def registro_fundacion_view(fundacion):
    return {
        "id": str(fundacion["_id"]),
        "nombre": fundacion["nombre"],
        "estado": fundacion["estado"],
        "mensaje": "Solicitud enviada. Un administrador revisará tu fundación; podrás iniciar sesión cuando sea aprobada.",
    }


def token_view(token, minutos, usuario):
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": minutos * 60,
        "usuario": usuario_view(usuario),
    }
