from sqlalchemy.orm import Mapped,mapped_column,sessionmaker,Session,declarative_base,relationship
from sqlalchemy import create_engine,ForeignKey,String
from dotenv import load_dotenv
import os

load_dotenv()

URL_DB = os.getenv("URL_DB")

engine = create_engine(URL_DB,connect_args={'check_same_thread': False})
SessionLocal = sessionmaker(bind=engine,autoflush=False,autocommit=False)
Base = declarative_base()

# Tabela do usuario
class DBUsuario(Base):
    __tablename__ = 'usuario'
    usuario_id: Mapped[int] = mapped_column(index=True,primary_key=True)
    google_id: Mapped[str] = mapped_column(unique=True,index=True,nullable=True)
    usuario_email: Mapped[str] = mapped_column(String(100),unique=True,index=True)
    usuario_senha: Mapped[str] = mapped_column(nullable=True)
    usuario_nome: Mapped[str] = mapped_column(String(100),index=True)
    foto_usuario: Mapped[str] = mapped_column(nullable=True)
    ativo: Mapped[bool] = mapped_column(index=True,default=True)

    wallpaper = relationship('DBWallpapers',back_populates='usuario')

# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil
# Adicionar foto de perfil


# Tabela Wallpapers
class DBWallpapers(Base):
    __tablename__ = 'wallpapers'
    wallpaper_id: Mapped[int] = mapped_column(index=True,primary_key=True)
    wallpaper_nome: Mapped[str] = mapped_column(String(150),index=True)
    wallpaper_genero: Mapped[str] = mapped_column(String(100),index=True)
    url_wallpaper: Mapped[str] = mapped_column(nullable=False)
    thumbnail_url: Mapped[str] = mapped_column(nullable=False)
    wallpaper_tamanho_arquivo: Mapped[float] = mapped_column(index=True)
    downloads: Mapped[int] = mapped_column(index=True,default=0)

    usuario_id: Mapped[str] = mapped_column(ForeignKey('usuario.usuario_id'),index=True)

    usuario = relationship('DBUsuario',back_populates='wallpaper')


Base.metadata.create_all(bind=engine)

def sessao_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
