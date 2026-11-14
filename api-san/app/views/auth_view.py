def usuario_view(usuario):
    return {
        "id": str(usuario["_id"]),
        "nombre": usuario.get("nombre"),
        "email": usuario.get("email"),
        "rol": usuario.get("rol"),
        "fundacionId": usuario.get("fundacionId"),
    }


def token_view(token, minutos, usuario):
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": minutos * 60,
        "usuario": usuario_view(usuario),
    }
