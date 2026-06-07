from celery_app import celery_app
import os
from dotenv import load_dotenv
from email.message import EmailMessage
from banco_dados import DBWallpapers
from banco_dados import SessionLocal
import smtplib
from PIL import Image

# Envia email para confirmar a exclusao logica da conta
@celery_app.task(bind=True)
def enviar_email_para_deletar_conta(self,dict_info: dict):
    SMTP_SERVER = os.getenv('SMTP_SERVER')
    SMTP_PORT = int(os.getenv('SMTP_PORT'))
    EMAIL_USER = os.getenv('EMAIL_USER')
    EMAIL_PASS = os.getenv('EMAIL_PASS')
    token = dict_info.get('token')
    email = dict_info.get('email')

    msg = EmailMessage()
    msg['Subject'] = "Exclusão de conta"
    msg['From'] = EMAIL_USER
    msg['To'] = email

    link = f"https://wallpapers/alterar-senha?token={token}"

    conteudo_html = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: auto; border: 1px solid #ddd; padding: 20px; border-radius: 10px;">
                <h2 style="color: #dc2626;">Exclusão de conta</h2>
                <p>Olá,</p>
                <p>Recebemos uma solicitação para excluir sua conta no <strong>Wallpapers</strong>.</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{link}" style="background-color: #dc2626; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; font-weight: bold; display: inline-block;">Excluir minha conta</a>
                </div>
                <p style="font-size: 0.9em; color: #666;">O link acima expira em 30 minutos.</p>
                <hr style="border: 0; border-top: 1px solid #eee;">
                <p style="font-size: 0.8em; color: #999;">Caso não tenha sido você, por favor ignore este e-mail por segurança.</p>
            </div>
        </body>
    </html>
    """

    msg.add_alternative(conteudo_html, subtype='html')

    # Dispara o e-mail diretamente aqui!
    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as smtp:
        smtp.login(EMAIL_USER, EMAIL_PASS)
        smtp.send_message(msg)

# Envia email para recuperar a senha
@celery_app.task(bind=True)
def enviar_email(self,dict_info: dict):
    SMTP_SERVER = os.getenv('SMTP_SERVER')
    SMTP_PORT = int(os.getenv('SMTP_PORT'))
    EMAIL_USER = os.getenv('EMAIL_USER')
    EMAIL_PASS = os.getenv('EMAIL_PASS')
    token = dict_info.get('token')
    email = dict_info.get('usuario_email')

    msg = EmailMessage()
    msg['Subject'] = "Recuperação de Senha"
    msg['From'] = EMAIL_USER
    msg['To'] = email

    link = f"https://wallpapers/alterar-senha?token={token}"

    conteudo_html = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: auto; border: 1px solid #ddd; padding: 20px; border-radius: 10px;">
                <h2 style="color: #2563eb;">Recuperação de Senha</h2>
                <p>Olá,</p>
                <p>Recebemos uma solicitação para redefinir a senha da sua conta no <strong>Wallpapers</strong>.</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{link}" style="background-color: #2563eb; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; font-weight: bold;">Redefinir Minha Senha</a>
                </div>
                <p style="font-size: 0.9em; color: #666;">O link acima expira em 15 minutos.</p>
                <hr style="border: 0; border-top: 1px solid #eee;">
                <p style="font-size: 0.8em; color: #999;">Caso não tenha sido você, por favor ignore este e-mail por segurança.</p>
            </div>
        </body>
    </html>
    """
    msg.add_alternative(conteudo_html, subtype='html')

    # Dispara o e-mail diretamente aqui!
    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as smtp:
        smtp.login(EMAIL_USER, EMAIL_PASS)
        smtp.send_message(msg)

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