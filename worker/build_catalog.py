# Genera catalog.db (SQLite) con el catálogo de ejercicios y alimentos de la aplicación
import os

os.environ['SQLALCHEMY_DATABASE_URL'] = 'sqlite:///catalog.db'

from backend.db.base import Base  # noqa: E402
from backend.db.session import engine  # noqa: E402
from backend.models import user, workout, nutrition, appointment, review, platform, billing, template  # noqa: E402,F401
from backend.services.catalog_seed import initialize_catalog  # noqa: E402

Base.metadata.create_all(bind=engine)
initialize_catalog(engine)
print('catalog.db creado')
