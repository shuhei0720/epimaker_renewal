"""起動口。Vercel と uvicorn はここの `app` を読み込む。"""

from app.main import create_app

app = create_app()
