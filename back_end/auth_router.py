from jose import jwt,JWTError
import os
from dotenv import load_dotenv
load_dotenv()
from banco_dados import sessao_db,DBUsuario,Session
from pydantic import EmailStr
from datetime import datetime,timedelta,timezone
from fastapi import Depends,HTTPException,APIRouter
from fastapi.security import OAuth2PasswordBearer
from redis_config import redis_client

auth_router = APIRouter(
    prefix='/auth',
    tags=['Autenticação']
)

oauth_token = OAuth2PasswordBearer(tokenUrl='/user/login-form')

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
TEMPO_REFRESH_TOKEN = int(os.getenv("TEMPO_REFRESH_TOKEN"))
TEMPO_ACCESS_TOKEN = int(os.getenv("TEMPO_ACCESS_TOKEN"))

# ===========
#   GOOGLE
# ===========



def criar_token_access(email: EmailStr,db: Session = Depends(sessao_db)):
    tempo = datetime.now(timezone.utc) + timedelta(minutes=TEMPO_ACCESS_TOKEN)
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_email == email).first()
    if not usuario:
        raise HTTPException(
            status_code=404,
            detail='Esse email não existe!'
        )
    # Verifica se o usuario esta ativo
    if not usuario.ativo:
        raise HTTPException(
            status_code=403,
            detail='Esse email não existe!'
        ) 
    
    dict_info = {
        'sub':str(usuario.usuario_id),
        'exp':tempo,
        'type':'access'
    }
    
    token = jwt.encode(dict_info,SECRET_KEY,ALGORITHM)

    return token

def criar_token_refresh(email: EmailStr,db: Session = Depends(sessao_db)):
    tempo = datetime.now(timezone.utc) + timedelta(days=TEMPO_REFRESH_TOKEN)
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_email == email).first()
    if not usuario:
        raise HTTPException(
            status_code=404,
            detail='Esse email não existe!'
        )
    # Verifica se o usuario esta ativo
    if not usuario.ativo:
        raise HTTPException(
            status_code=403,
            detail='Esse email não existe!'
        )
    dict_info = {
        'sub':str(usuario.usuario_id),
        'exp':tempo,
        'type':'refresh'
    }
    
    token = jwt.encode(dict_info,SECRET_KEY,ALGORITHM)

    key = f'refresh:{usuario.usuario_id}'
    # Adiciona o token no redis
    redis_client.set(name=key,value=token,ex=tempo)

    return token

def verificar_token_access(token: str = Depends(oauth_token),db: Session = Depends(sessao_db)):
    try:
        dict_info = jwt.decode(token,SECRET_KEY,algorithms=[ALGORITHM])
        usuario_id = dict_info.get('sub')
        tipo = dict_info.get('type')
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail='Token invalido'
        )
    if tipo != 'access':
        raise HTTPException(
            status_code=400,
            detail='O token precisa ser do tipo access!'
        )
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_id == usuario_id).first()
    if not usuario:
        raise HTTPException(
            status_code=404,
            detail='Usuario não existe!'
        )
    # Verifica se o usuario esta ativo
    if not usuario.ativo:
        raise HTTPException(
            status_code=403,
            detail='Esse email não existe!'
        )
        
    return usuario

def verificar_token_refresh(token: str = Depends(oauth_token), db: Session = Depends(sessao_db)):
    try:
        dict_info = jwt.decode(token,SECRET_KEY,algorithms=[ALGORITHM])
        usuario_id = dict_info.get('sub')
        tipo = dict_info.get('type')
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail='Token invalido'
        )
    if tipo != 'refresh':
        raise HTTPException(
            status_code=400,
            detail='Token precisa ser do tipo refresh'
        )
    
    # Verifica se o token é o mesmo que está no redis
    token_redis = redis_client.get(f'refresh:{usuario_id}')
    if not token_redis or token_redis != token:
        raise HTTPException(
            status_code=401,
            detail='Token inválido ou diferente do que está salvo no cache!'
        )

    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_id == usuario_id).first()
    if not usuario:
        raise HTTPException(
            status_code=404,
            detail='Usuario nao existe'
        )
    # Verifica se o usuario esta ativo 
    if not usuario.ativo:
        raise HTTPException(
            status_code=403,
            detail='O usuário não está ativo.'
        )
    return usuario

@auth_router.post('/refresh')
async def gerar_token_refresh(usuario: DBUsuario = Depends(verificar_token_refresh), db: Session = Depends(sessao_db)):
    access_token = criar_token_access(usuario.usuario_email,db)
    refresh_token = criar_token_refresh(usuario.usuario_email,db)
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'type':'Bearer'
    }
