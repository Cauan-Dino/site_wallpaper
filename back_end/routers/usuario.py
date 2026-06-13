from fastapi import APIRouter,Depends,HTTPException
from bodymodel import BODYUsuarioCadastro,BODYUsuarioLogin,BODYDeletarUsuario,BODYRecuperarSenha,BODYRedefinirSenha,BODYEnviarEmailParaExcluirConta,BODYConfirmarExclusaoConta
from banco_dados import DBUsuario,Session,sessao_db
from auth_router import criar_token_access,criar_token_refresh,verificar_token_access
from criptografia import criptografar_senha,bcrypt_context
import secrets
from fastapi.security import OAuth2PasswordRequestForm
from datetime import datetime,timedelta, timezone
from jose import jwt, JWTError
import os
from dotenv import load_dotenv
from celery_app.tasks.tasks_enviar_email import enviar_email,enviar_email_para_deletar_conta

load_dotenv()

SECRET_KEY_EMAIL = os.getenv("SECRET_KEY_EMAIL")
SECRET_KEY = os.getenv("SECRET_KEY")

usuario_path = APIRouter(
    prefix='/user',
    tags=['Login']
)

# Cadastra o usuario
@usuario_path.post('/cadastro')
async def cadastrar_usuario(body: BODYUsuarioCadastro, db: Session = Depends(sessao_db)):
    # Verifica se o email ja existe
    email = db.query(DBUsuario).filter(DBUsuario.usuario_email == body.usuario_email).first()
    if email and email.ativo:
        raise HTTPException(
            status_code=400,
            detail='Ocorreu um erro!'
        )
    # Verifica se as senhas possem mais de 6 caracteres
    if len(body.usuario_senha) < 6 or len(body.confirmar_senha) < 6:
        raise HTTPException(
            status_code=400,
            detail='A senha precisa possuir mais de 6 caracteres!'
        )
    # Verifica se as senhas sao iguais
    if not secrets.compare_digest(body.usuario_senha,body.confirmar_senha):
        raise HTTPException(
            status_code=400,
            detail='As senhas precisam ser iguais!'
        )

    # Criptografa a senha
    senha_criptografada = criptografar_senha(body.usuario_senha)
    dict_info = {
        'usuario_nome':body.usuario_nome,
        'usuario_senha':senha_criptografada,
        'usuario_email':body.usuario_email
    }
        
    if email and not email.ativo:
        # Muda o nome de usuario e senha caso o email ja exista
        email.usuario_nome = dict_info.get('usuario_nome')
        email.usuario_senha = dict_info.get('usuario_senha')
        email.ativo = True
    else:
        # Adiciona o usuario no banco de dados caso nao exista
        email = DBUsuario(**dict_info,ativo=True)
        db.add(email)
   
    db.commit()
    db.refresh(email)

    return {'message':'Usuário cadastrado com sucesso!'}



# Permite o usuario fazer login
@usuario_path.post('/login')
async def login(body: BODYUsuarioLogin, db: Session = Depends(sessao_db)):
    # Verifica se o usuario existe
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_email == body.usuario_email, DBUsuario.ativo == True).first()
    if not usuario:
        raise HTTPException(
            status_code=401,
            detail='Senha ou email incorretos!'
        )
    
    # Verifica se o usuario fez login pelo google
    if usuario.google_id and not usuario.usuario_senha:
        raise HTTPException(
            status_code=400,
            detail='Esta conta foi criada via Google. Por favor, faça login com o Google ou defina uma senha.'
        )

    # Verifica se a senha esta correta
    if not bcrypt_context.verify(body.usuario_senha,usuario.usuario_senha):
        raise HTTPException(
            status_code=401,
            detail='Senha ou email incorretos!'
        )
    
    # Cria os tokens 
    access_token = criar_token_access(usuario.usuario_email,db)
    refresh_token = criar_token_refresh(usuario.usuario_email,db)

    return {
        'access_token':access_token,
        'refresh_token':refresh_token,
        'type':'Bearer'
    }



@usuario_path.post('/login-form')
async def login_form(
    formulario: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(sessao_db)
    ):
    # Verifica se o email existe
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_email == formulario.username).first()
    senha_verificada = bcrypt_context.verify(formulario.password, usuario.usuario_senha)
    if not usuario or not senha_verificada:
        raise HTTPException(
            status_code=401,
            detail='Senha ou email incorretos!'
        )
    
    access_token = criar_token_access(email=usuario.usuario_email,db=db)
    refresh_token = criar_token_refresh(email=usuario.usuario_email,db=db)

    return {
        "access_token": access_token,
        "refresh_token":refresh_token,
        "token_type": "Bearer"
    }



# Envia email para recuperar senha
@usuario_path.post('/recuperar-senha')
async def recuperar_senha(
    body: BODYRecuperarSenha,
    usuario_token: DBUsuario = Depends(verificar_token_access)
    ):
    # Verifica se o email eh igual ao que esta logado
    if body.email != usuario_token.usuario_email:
        raise HTTPException(
            status_code=401,
            detail='Esse email não corresponde ao email logado.'
        )
    
    # Token de expiracao
    expiracao = datetime.now(timezone.utc) + timedelta(minutes=15)
    payload = {"sub": body.email, "exp": expiracao}
    token = jwt.encode(payload, SECRET_KEY_EMAIL, algorithm="HS256")

    # Dicionario com as informacoes que serao enviadas para o broker
    dict_info = {
        'usuario_email':body.email,
        'token':token
    }

    enviar_email(dict_info)

    return {'message':'Verifique seu email em instantes!'}



# Altera a senha do usuario
@usuario_path.patch('/alterar-senha')
async def alterar_senha(
    body: BODYRedefinirSenha,
    db: Session = Depends(sessao_db)
    ):
    try:
        # Pega o email do usuario pelo token
        payload = jwt.decode(body.token,SECRET_KEY_EMAIL,algorithms=["HS256"])
        email = payload.get('sub')
    except JWTError as e:
        raise HTTPException(
            status_code=401,
            detail=f'Token inválido ou expirado!'
        )
    
    # Verifica se o email existe
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_email == email).first()
    if usuario is None:
        raise HTTPException(
            status_code=404,
            detail='Esse email não existe!'
        )
    
    # Verifica se as senhas sao iguais
    if body.senha != body.confirmar_senha:
        raise HTTPException(
            status_code=400,
            detail='As senhas precisam ser iguais!'
        )

    # Verifica se as duas senhas sao iguais
    if len(body.senha) < 6:
        raise HTTPException(
            status_code=400,
            detail='A senha deve conter no mínimo 6 dígitos!'
        )
    
    # Verifica se a senha é igual a que esta no banco de dados
    if bcrypt_context.verify(body.senha,usuario.usuario_senha):
        raise HTTPException(
            status_code=400,
            detail='A senha não pode ser igual a senha atual!'
        )

    # Criptografa a senha
    senha_criptografada = criptografar_senha(body.senha)

    # Altera a senha do usuario
    usuario.usuario_senha = senha_criptografada
    db.commit()
    db.refresh(usuario)

    return {'message':'Senha alterada com sucesso.'}



# Envia email para excluir a conta
@usuario_path.post('/enviar/email/excluir-conta')
async def envia_email_para_excluir_conta(
    body: BODYEnviarEmailParaExcluirConta,
    usuario_token: DBUsuario = Depends(verificar_token_access)
    ):
    # Verifica se o email eh igual ao que esta logado
    if body.email != usuario_token.usuario_email:
        raise HTTPException(
            status_code=401,
            detail='Esse email não corresponde ao email logado.'
        )
    
    # Verifica se a senha esta certa
    if not bcrypt_context.verify(body.senha,usuario_token.usuario_senha):
        raise HTTPException(
            status_code=401,
            detail='Senha incorreta!'
        )
    
    # Cria o token que sera utilizado no email
    expiracao = datetime.now(timezone.utc) + timedelta(minutes=30)
    payload = {'sub':body.email,'exp':expiracao}
    token = jwt.encode(payload,SECRET_KEY_EMAIL,algorithm='HS256')

    dict_info = {
        'email':body.email,
        'token':token
    }
    enviar_email_para_deletar_conta.delay(dict_info)

    return {'message':'Confirme a exclusão da sua conta no seu email!'}
    


# Exclui a conta caso usuario clique no link do email
@usuario_path.patch('/excluir/conta')
async def exclui_conta(
    body: BODYConfirmarExclusaoConta,
    db: Session = Depends(sessao_db)
    ):
    try:
        payload = jwt.decode(body.token,SECRET_KEY_EMAIL,algorithms=['HS256'])
        email = payload.get('sub')
    except JWTError:
        raise HTTPException(
            status_code=401,
            detail='Token inválido'
        )
    
    # Verifica se o email existe
    usuario = db.query(DBUsuario).filter(DBUsuario.usuario_email == email).first()
    if not usuario:
        raise HTTPException(
            status_code=404,
            detail='Esse email não existe'
        )
    
    # Exclui logicamente usuario
    usuario.ativo = False
    db.commit()
    db.refresh(usuario)

    return {'message':'Usuário deletado com sucesso!'}

