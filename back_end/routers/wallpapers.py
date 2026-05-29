from fastapi import APIRouter,HTTPException,Depends,UploadFile, File,Form
from banco_dados import DBWallpapers,Session,sessao_db,DBUsuario
from redis_config import redis_client
import shutil
import os
import json
from fastapi.responses import FileResponse
import uuid
from auth_router import verificar_token_access
from bodymodel import BODYWallpapers
from typing import Optional
from sqlalchemy import desc


wallpaper_router =APIRouter(
    prefix='/wallpaper',
    tags=['wallpapers']
)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)



# Envia o wallpaper pro site
@wallpaper_router.post('/upload')
async def upload_wallpaper(
    wallpaper_nome: str = Form(...),
    wallpaper_genero: str = Form(...),
    file :UploadFile = File(...),
    db: Session = Depends(sessao_db),
    token: DBUsuario = Depends(verificar_token_access)
    ):
    # Verifica o tamanho do arquivo
    tamanho_arquivo_kb = file.size / 1024
    limite_mb = 5
    if tamanho_arquivo_kb > limite_mb * 1024:
         raise HTTPException(
              status_code=413,
              detail= f'Arquivo muito grande! Máximo permitido é de {limite_mb}'
         )
    extensao = file.filename.split('.')[-1].lower()
    if extensao not in ['jpg', 'jpeg', 'png']:
        raise HTTPException(status_code=400, detail="Formato de imagem inválido!")

    # 2. Gerar um nome único para o arquivo (evita sobrescrever arquivos com mesmo nome)
    nome_arquivo = f"{uuid.uuid4()}.{extensao}"
    caminho_final = os.path.join(UPLOAD_DIR, nome_arquivo)

    # 3. Salvar o arquivo no disco
    try:
        with open(caminho_final, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception:
        raise HTTPException(status_code=500, detail="Erro ao salvar o arquivo.")

    # 4. Salvar a referência (URL/Caminho) no Banco de Dados
    # Supondo que você tenha uma tabela DBWallpaper
    novo_wallpaper = DBWallpapers(
        wallpaper_nome=wallpaper_nome,
        wallpaper_genero=wallpaper_genero,
        wallpaper_tamanho_arquivo=round(tamanho_arquivo_kb,2),
        url_wallpaper = f"/uploads/{nome_arquivo}",
        usuario_id=token.usuario_id,
        dowloads=0
    )
    db.add(novo_wallpaper)
    db.commit()
    db.refresh(novo_wallpaper)

    return {"message": "Wallpaper enviado com sucesso!", "url": novo_wallpaper.url_wallpaper}



# Mostra todos os wallpapers cadastrados
@wallpaper_router.get('/mostrar')
async def mostrar_wallpaper(
    page: int = 1,
    nome: str = None, 
    genero: str = None, 
    tamanho_min: int = None, 
    tamanho_max: int = None, 
    db: Session = Depends(sessao_db)
    ):
    limit = 35
    
    # Chave do redis
    key = f'wallpapers_mostrar:page={page}&limit={limit}&nome={nome}&genero={genero}&tamanho_min={tamanho_min}&tamanho_max={tamanho_max}'
    # Verifica se existe no redis
    redis = redis_client.get(key)
    ttl = redis_client.ttl(key)
    if redis:
        return {
            'redis':json.loads(redis),
            'ttl':ttl
        }

    query = db.query(DBWallpapers)
    # busca wallpaper nome
    if nome:
        query = query.filter(DBWallpapers.wallpaper_nome == nome)
    # Genero
    if genero:
        query = query.filter(DBWallpapers.wallpaper_genero == genero)
    # tamanho MIN
    if tamanho_min: 
        query = query.filter(DBWallpapers.wallpaper_tamanho_arquivo >= tamanho_min)
    # tamanho MAX
    if tamanho_max:
        query = query.filter(DBWallpapers.wallpaper_tamanho_arquivo <= tamanho_max)
    
    wallpaper = query.offset((page-1)*limit).limit(limit).all()
    
    # Adiciona a busca no redis
    if not wallpaper:
        raise HTTPException(
            status_code=400,
            detail='Nenhum resultado encontrado!'
        )
    
    formatacao = {
        'page':page,
        'genero':genero,
        'limite':limit,
        'tamanho_min':tamanho_min,
        'tamanho_max':tamanho_max,
        'paginacao':[
            {
                'nome_wallpaper':valor.wallpaper_nome,
                'genero':valor.wallpaper_genero,
                'tamanho':f'{valor.wallpaper_tamanho_arquivo} kb',
                'usuario':valor.usuario.usuario_nome
            }
            for valor in wallpaper
        ]
    }

    # Adiciona no redis
    redis_client.setex(key,120,json.dumps(formatacao))

    return formatacao



# Dowload o wallpaper
@wallpaper_router.get('/dowload/{wallpaper_id}')
async def dowload_wallpaper(
    wallpaper_id: int, 
    db: Session = Depends(sessao_db)
    ):
    # Verifica se o wallpaper existe
    wallpaper = db.query(DBWallpapers).filter(DBWallpapers.wallpaper_id == wallpaper_id).first()
    if not wallpaper:
        raise HTTPException(
            status_code=404,
            detail='Esse wallpaper não existe!'
        )

    wallpaper.dowloads += 1
    db.commit()

    caminho_arquivo = os.path.join(UPLOAD_DIR, os.path.basename(wallpaper.url_wallpaper))
    return FileResponse(path=caminho_arquivo, filename=f"{wallpaper.wallpaper_nome}.png")



# Mostra os 100 wallpapers mais baixados
@wallpaper_router.get('/mais-baixados')
async def wallpapers_mais_baixados(db: Session = Depends(sessao_db)):
    # Chave do redis
    key = 'wallpapers_mais_baixados:'
    cache = redis_client.get(key)
    ttl = redis_client.ttl(key)
    if cache:
        return {'message':json.loads(cache),'ttl':ttl}
    
    wallpapers = db.query(DBWallpapers).order_by(desc(DBWallpapers.dowloads)).all()
    if not wallpapers:
        raise HTTPException(
            status_code=400,
            detail='Ainda não existe nenhum wallpaper cadastrado!'
        )

    # Limita para 100 dowloads
    for i in range(100):
        lista = [
            {
                f'Nome wallpaper: {valor.wallpaper_nome}':{
                    'wallpaper_nome': valor.wallpaper_nome,
                    'wallpaper_genero':valor.wallpaper_genero,
                    'wallpaper_id': valor.wallpaper_id,
                    'tamanho_arquivo': valor.wallpaper_tamanho_arquivo,
                    'dowloads': valor.dowloads,
                    'usuario_nome': valor.usuario.usuario_nome
                }
            }
            for valor in wallpapers
        ]
    
    # Adiciona o valor no cache
    redis_client.setex(key,600,json.dumps(lista))

    return lista



# Deleta um wallpaper
@wallpaper_router.delete('/deletar/{wallpaper_id}')
async def deletar_wallpaper(wallpaper_id: int,db: Session = Depends(sessao_db),token: DBUsuario = Depends(verificar_token_access)):
    # Verifica se o wallpaper existe
    wallpaper = db.query(DBWallpapers).filter(
        DBWallpapers.wallpaper_id == wallpaper_id,
        DBWallpapers.usuario_id == token.usuario_id
    ).first()
    if not wallpaper:
        raise HTTPException(
            status_code=404,
            detail='Esse wallpaper não existe!'
        )
    # Deleta o arquivo físico da pasta uploads
    nome_arquivo_fisico = wallpaper.url_wallpaper.split('/')[-1]
    caminho_arquivo = os.path.join(UPLOAD_DIR, nome_arquivo_fisico)
    
    if os.path.exists(caminho_arquivo):
        os.remove(caminho_arquivo)
    
    # Deleta o wallpaper do banco de dados
    db.delete(wallpaper)
    db.commit()

    return {'message':f'{wallpaper.usuario.usuario_nome} deletou o wallpaper {wallpaper.wallpaper_nome}'}



# Altera um wallpaper
@wallpaper_router.put('/upload/{wallpaper_id}')
async def alterar_wallpaper(
    wallpaper_id: int,
    token: DBUsuario = Depends(verificar_token_access),
    db: Session = Depends(sessao_db),
    nome: Optional[str] = Form(None),
    genero: Optional[str] = Form(None),
    file: UploadFile = File(None)
    ):
    # Verifica se o wallpaper existe
    wallpaper = db.query(DBWallpapers).filter(DBWallpapers.usuario_id == token.usuario_id, DBWallpapers.wallpaper_id == wallpaper_id).first()
    if not wallpaper:
        raise HTTPException(
            status_code=404,
            detail='Esse wallpaper não existe!'
        )

    # Verifica Nome
    if nome:
        wallpaper.wallpaper_nome = nome
    # Verifica genero
    if genero:
        wallpaper.wallpaper_genero = genero
    # Verifica file
    if file:
        tamanho_arquivo_kb = file.size / 1024
        limite_mb = 5
        if tamanho_arquivo_kb > limite_mb * 1024:
            raise HTTPException(
                status_code=413,
                detail= f'Arquivo muito grande! Máximo permitido é de {limite_mb}'
            )
        extensao = file.filename.split('.')[-1].lower()
        if extensao not in ['jpg', 'jpeg', 'png']:
            raise HTTPException(status_code=400, detail="Formato de imagem inválido!")

        # 2. Gerar um nome único para o arquivo (evita sobrescrever arquivos com mesmo nome)
        nome_arquivo = f"{uuid.uuid4()}.{extensao}"
        caminho_final = os.path.join(UPLOAD_DIR, nome_arquivo)

        # 3. Salvar o arquivo no disco
        try:
            with open(caminho_final, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        except Exception:
            raise HTTPException(status_code=500, detail="Erro ao salvar o arquivo.")
        
        # Adiciona no banco de dados
        wallpaper.wallpaper_tamanho_arquivo = tamanho_arquivo_kb
        wallpaper.url_wallpaper = f"/uploads/{nome_arquivo}"
    
    db.commit()
    db.refresh(wallpaper)

    return {'message':f'Wallpaper alterado com sucesso'}