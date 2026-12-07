import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOADS_DIR"] = f"{_tmp}/uploads"
os.environ["SECRET_KEY"] = "chave-de-teste-com-mais-de-32-bytes-ok"
