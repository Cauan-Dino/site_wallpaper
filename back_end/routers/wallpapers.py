from fastapi import APIRouter,HTTPException,Depends,UploadFile, File,Form
from banco_dados import DBWallpapers,Session,sessao_db,DBUsuario
from redis_config import redis_client
import shutil
import os
import json
from fastapi.responses import FileResponse
import uuid
from auth_router import verificar_token_access
from dotenv import load_dotenv
from typing import Optional
from sqlalchemy import desc
from celery_app.tasks.task_enviar_wallpaper_pro_site import processar_wallpaper_task
from verificar_virus_no_arquivo import verificar_virus_path
from PIL import Image

load_dotenv()

wallpaper_router =APIRouter(
    prefix='/wallpaper',
    tags=['wallpapers']
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

PUBLIC_BASE_URL = os.getenv('PUBLIC_BASE_URL')
MAX_UPLOAD_MB = int(os.getenv('MAX_UPLOAD_MB'))
STORAGE_PATH = os.getenv('STORAGE_PATH','/app/media/wallpapers')


# Envia o wallpaper pro site
@wallpaper_router.post("/upload")
async def upload_wallpaper(
    wallpaper_nome: str = Form(...),
    wallpaper_genero: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(sessao_db),
    token: DBUsuario = Depends(verificar_token_access)
):
    max_bytes = MAX_UPLOAD_MB * 1024 * 1024

    # =========================
    # VALIDAÇÃO DE EXTENSÃO
    # =========================
    if not file.filename or "." not in file.filename:
        raise HTTPException(status_code=400, detail="Arquivo inválido")

    extensao = file.filename.rsplit(".", 1)[-1].lower()

    if extensao not in ["jpg", "jpeg", "png"]:
        raise HTTPException(status_code=400, detail="Formato de imagem inválido")

    # =========================
    # VALIDAÇÃO MIME (anti bypass)
    # =========================
    if file.content_type not in ["image/jpeg", "image/png"]:
        raise HTTPException(status_code=400, detail="MIME inválido")

    # =========================
    # PREPARAÇÃO DO ARQUIVO
    # =========================
    nome_arquivo = f"{uuid.uuid4()}.{extensao}"

    PASTA_TEMP = "/app/media/temp"
    os.makedirs(PASTA_TEMP, exist_ok=True)

    caminho_temporario = os.path.join(PASTA_TEMP, nome_arquivo)

    tamanho_arquivo = 0

    # =========================
    # STREAMING COM LIMITE
    # =========================
    try:
        with open(caminho_temporario, "wb") as buffer:
            while chunk := await file.read(1024 * 1024):
                tamanho_arquivo += len(chunk)

                if tamanho_arquivo > max_bytes:
                    os.remove(caminho_temporario)
                    raise HTTPException(
                        status_code=413,
                        detail=f"Arquivo muito grande! Máximo permitido é {MAX_UPLOAD_MB}MB"
                    )

                buffer.write(chunk)

    except Exception:
        if os.path.exists(caminho_temporario):
            os.remove(caminho_temporario)
        raise

    # =========================
    # VALIDAÇÃO REAL DA IMAGEM
    # =========================
    try:
        with Image.open(caminho_temporario) as img:
            img.load()
    except Exception:
        if os.path.exists(caminho_temporario):
            os.remove(caminho_temporario)
        raise HTTPException(status_code=400, detail="Arquivo não é uma imagem válida")

    # =========================
    # ANTIVÍRUS
    # =========================
    
    verificar_virus_path(caminho_temporario)

    # =========================
    # PAYLOAD CELERY
    # =========================
    dict_info = {
        "caminho_arquivo_original": caminho_temporario,
        "wallpaper_tamanho_arquivo": tamanho_arquivo,
        "wallpaper_nome": wallpaper_nome,
        "wallpaper_genero": wallpaper_genero,
        "url_wallpaper": f"{PUBLIC_BASE_URL}/media/wallpapers/{nome_arquivo}",
        "url_thumbnail": f"{PUBLIC_BASE_URL}/media/thumbnails/{nome_arquivo}",
        "usuario_id": token.usuario_id
    }
    
    processar_wallpaper_task.delay(dict_info)

    return {
        "message": "Wallpaper enviado com sucesso! Processamento iniciado em background."
    }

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
@wallpaper_router.get('/download/{wallpaper_id}')
async def download_wallpaper(
    wallpaper_id: int, 
    db: Session = Depends(sessao_db)
):
    # 1. Verifica se o wallpaper existe no banco
    wallpaper = db.query(DBWallpapers).filter(DBWallpapers.wallpaper_id == wallpaper_id).first()
    if not wallpaper:
        raise HTTPException(
            status_code=404,
            detail='Esse wallpaper não existe!'
        )

    # 2. Incrementa o contador de downloads de forma segura
    wallpaper.downloads += 1 
    db.commit()

    # 3. Monta o caminho apontando exatamente para onde o Celery salvou o arquivo final
    nome_real_arquivo = os.path.basename(wallpaper.url_wallpaper)
    
    # Ajustado para a pasta física que configuramos no contêiner do Celery
    PASTA_WALLPAPERS_FINAL = "/app/media/wallpapers" 
    caminho_arquivo = os.path.join(PASTA_WALLPAPERS_FINAL, nome_real_arquivo)

    # Verifica por segurança se o arquivo realmente existe fisicamente no HD antes de tentar enviar
    if not os.path.exists(caminho_arquivo):
        raise HTTPException(
            status_code=404,
            detail="O arquivo físico do wallpaper não foi encontrado no servidor."
        )

    # 4. Extrai a extensão real do arquivo (jpg, png, etc.) para o download vir perfeito
    extensao_real = nome_real_arquivo.split('.')[-1]
    nome_download = f"{wallpaper.wallpaper_nome}.{extensao_real}"

    # 5. Retorna o arquivo binário para o navegador iniciar o download
    return FileResponse(
        path=caminho_arquivo, 
        filename=nome_download,
        media_type="application/octet-stream" # Força o navegador a baixar em vez de só abrir a imagem na aba
    )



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