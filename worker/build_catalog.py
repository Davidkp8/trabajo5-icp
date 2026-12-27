import os

os.environ['SQLALCHEMY_DATABASE_URL'] = 'sqlite:///catalog.db'

from backend.db.base import Base
from backend.db.session import engine
from backend.models import user, workout, nutrition, appointment, review, platform, billing, template
from backend.services.catalog_seed import initialize_catalog

Base.metadata.create_all(bind=engine)
initialize_catalog(engine)
print('catalog.db creado')
