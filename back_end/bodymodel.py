from pydantic import BaseModel,EmailStr,Field
from typing import Optional
from fastapi import Form

# Usuario login
class BODYUsuarioLogin(BaseModel):
    usuario_email: EmailStr
    usuario_senha: str

# Usuario cadastro
class BODYUsuarioCadastro(BaseModel):
    usuario_nome: str
    usuario_email: EmailStr
    usuario_senha: str = Field(...,min_length=6)
    confirmar_senha: str = Field(...,min_length=6)

# Wallpapers
class BODYWallpapers(BaseModel):
    wallpaper_nome: str
    wallpaper_genero: str
    class Config:

        from_attributes = True

# Deletar o usuario
class BODYDeletarUsuario(BaseModel):
    email: EmailStr
    senha: str

# Body passado para enviar o email de recuperacao de senha
class BODYRecuperarSenha(BaseModel):
    email: EmailStr

# Body para redefinir a senha
class BODYRedefinirSenha(BaseModel):
    senha: str = Field(...,min_length=6)
    confirmar_senha: str = Field(...,min_length=6)
    token: str

# Body para enviar email para excluir conta
class BODYEnviarEmailParaExcluirConta(BaseModel):
    email: EmailStr
    senha: str

# Body que confirma a exclusao da conta caso o usuario clique no email
class BODYConfirmarExclusaoConta(BaseModel):
    token: str

# Modelo Pydantic para validar o corpo da requisição que vem do Front-end
class BODYLoginRequest(BaseModel):
    token: str