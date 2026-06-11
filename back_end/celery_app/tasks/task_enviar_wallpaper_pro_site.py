from celery_app.celery_app import celery_app
import os
from banco_dados import DBWallpapers
from banco_dados import SessionLocal
from PIL import Image


# Upload do wallpaper pro site
@celery_app.task(bind=True)
def processar_wallpaper_task(self, dict_info: dict):
    db = SessionLocal()
    
    caminho_original = dict_info.get('caminho_arquivo_original')
    wallpaper_tamanho_arquivo = dict_info.get('wallpaper_tamanho_arquivo')
    wallpaper_nome = dict_info.get('wallpaper_nome')
    wallpaper_genero = dict_info.get('wallpaper_genero')
    url_wallpaper = dict_info.get('url_wallpaper')
    url_thumbnail = dict_info.get('url_thumbnail') # Capturando a string da URL
    usuario_id = dict_info.get('usuario_id')

    # Define as pastas físicas de destino dentro do container
    pasta_media = "/app/media"
    pasta_wallpapers = os.path.join(pasta_media, "wallpapers")
    pasta_thumbnails = os.path.join(pasta_media, "thumbnails")
    
    os.makedirs(pasta_wallpapers, exist_ok=True)
    os.makedirs(pasta_thumbnails, exist_ok=True)
    
    nome_arquivo = os.path.basename(caminho_original)
    
    caminho_wallpaper_final = os.path.join(pasta_wallpapers, nome_arquivo)
    caminho_thumbnail_final = os.path.join(pasta_thumbnails, nome_arquivo)

    try:
        # 1. Abre a imagem original temporária usando o Pillow
        with Image.open(caminho_original) as img:
            
            # PASSO A: OTIMIZAR E COMPACTAR O WALLPAPER PRINCIPAL
            if img.mode in ("RGBA", "P"):
                wallpaper_rgb = img.convert("RGB")
            else:
                wallpaper_rgb = img
            
            wallpaper_rgb.save(caminho_wallpaper_final, "JPEG", optimize=True, quality=85)
            print(f"[Celery] Wallpaper otimizado salvo em: {caminho_wallpaper_final}")

            # PASSO B: REDIMENSIONAR E CRIAR O THUMBNAIL
            tamanho_maximo_thumb = (400, 400)
            img.thumbnail(tamanho_maximo_thumb, Image.Resampling.LANCZOS)
            
            if img.mode in ("RGBA", "P"):
                thumb_rgb = img.convert("RGB")
            else:
                thumb_rgb = img
                
            thumb_rgb.save(caminho_thumbnail_final, "JPEG", optimize=True, quality=75)
            print(f"[Celery] Thumbnail criado em: {caminho_thumbnail_final}")

        # PASSO C: LIMPEZA DOS ARQUIVOS TEMPORÁRIOS BRUTOS
        if os.path.exists(caminho_original):
            os.remove(caminho_original)
            print(f"[Celery] Arquivo temporário original removido: {caminho_original}")
        
        # 🌟 CORREÇÃO 3: Salvando a STRING da URL da thumbnail, e não o objeto Python
        wallpaper = DBWallpapers(
            wallpaper_nome=wallpaper_nome,
            wallpaper_genero=wallpaper_genero,
            url_wallpaper=url_wallpaper,
            thumbnail_url=url_thumbnail, # Agora salvando a string da URL (/media/thumbnails/...)
            wallpaper_tamanho_arquivo=wallpaper_tamanho_arquivo,
            usuario_id=usuario_id
        )

        db.add(wallpaper)
        db.commit()
        db.refresh(wallpaper)

        return {"status": "sucesso", "wallpaper": caminho_wallpaper_final, "thumbnail": caminho_thumbnail_final}

    except Exception as exc:
        db.rollback() # Segurança para não deixar transações pendentes se o banco der erro
        print(f"[Celery] Erro crítico ao processar imagem: {str(exc)}")
        raise exc
    finally:
        db.close() # Sempre fecha a sessão do banco ao concluir a task