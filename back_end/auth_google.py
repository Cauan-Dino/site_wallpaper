from fastapi import APIRouter,Depends, HTTPException, status
from dotenv import load_dotenv
import os
from bodymodel import BODYLoginRequest
from google.oauth2 import id_token
from google.auth.transport import requests 
from banco_dados import sessao_db, Session,DBUsuario
from auth_router import criar_token_access,criar_token_refresh
from sqlalchemy import or_
from fastapi.responses import RedirectResponse

load_dotenv()

GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
GOOGLE_REDIRECT_URI = os.getenv('GOOGLE_REDIRECT_URI')

router = APIRouter(
    tags=['Google autenticação']
)

@router.post("/api/auth/google")
async def google_login(
    data: BODYLoginRequest,
    db: Session = Depends(sessao_db)
    ):
    try:
        # Valida o token JWT diretamente com os servidores do Google
        id_info = id_token.verify_oauth2_token(
            data.token, 
            requests.Request(), 
            GOOGLE_CLIENT_ID
        )

        # Se o token for válido, o Google retorna as informações do usuário
        google_id = id_info.get("sub")      # ID único do usuário no Google
        email_usuario = id_info.get('email')
        nome_usuario = id_info.get("name")
        foto_usuario = id_info.get("picture")
        
        # Busca se o usuário já existe (por google_id ou por e-mail)
        usuario = db.query(DBUsuario).filter(
            or_(DBUsuario.google_id == google_id, DBUsuario.usuario_email == email_usuario)
        ).first()
        
        # Se o usuário EXISTE no banco
        if usuario: 
            # Existe mas a conta esta desativada
            if not usuario.ativo:
                usuario.usuario_nome = nome_usuario
                usuario.foto_usuario = foto_usuario
                usuario.ativo = True
                usuario.google_id = google_id
            # Ele existe e JÁ ESTÁ ATIVO (Vincula o Google ID se estiver vazio)
            else:
                if usuario.google_id is None:
                    usuario.google_id = google_id
        
        # Adiciona as informacoes novas caso o usuario nao exista no banco de dados
        else:
            usuario = DBUsuario(
                google_id=google_id,
                usuario_email=email_usuario,
                usuario_nome=nome_usuario,
                foto_usuario=foto_usuario
            )
            db.add(usuario)
        
        db.commit()
        db.refresh(usuario)
        
        access_token = criar_token_access(usuario.usuario_email,db)
        refresh_token = criar_token_refresh(usuario.usuario_email,db)

        return {
            'access_token':access_token,
            'refresh_token':refresh_token,
            'token_type':'Bearer'
        }

    except ValueError:
        db.rollback()
        # Caso o token seja inválido, expirado ou adulterado
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token do Google inválido ou expirado"
        )