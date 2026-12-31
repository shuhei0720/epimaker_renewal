"""Claude の SDK を読み込む時機。起動を軽くするため、AI生成を使うときまで読み込まない。"""

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[4]
MAKE_GENERATOR = """
from app.features.ai.claude_client import ClaudeEpisodeGenerator
from app.lib.config import Settings
ClaudeEpisodeGenerator(Settings(_env_file=None, secret_key="k" * 32, anthropic_api_key="x"))
"""


def sdk_loaded_after(statements: str, workdir: Path) -> bool:
    """別のプロセスで statements を実行し、Claude の SDK が読み込まれたかを返す。

    同じプロセスでは、ほかのテストが先に SDK を読み込んでいると確かめられない。
    実行する人の環境変数や .env に結果を左右させず、子のプロセスに本物の値も渡さないよう、
    空のディレクトリで、必要な環境変数だけを渡して動かす。
    """
    code = f"import sys\n{statements}\nprint('anthropic' in sys.modules)"
    result = subprocess.run(  # noqa: S603 - 実行するのは、このテストが組み立てた固定の文だけ
        [sys.executable, "-c", code],
        cwd=workdir,
        env={"APP_ENV": "development", "PYTHONPATH": str(BACKEND_DIR)},
        capture_output=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    answer = result.stdout.split()[-1]
    assert answer in (b"True", b"False"), result.stdout.decode(errors="replace")
    return answer == b"True"


def test_アプリを読み込んだだけでは_ClaudeのSDKを読み込まない(tmp_path: Path) -> None:
    assert sdk_loaded_after("import main", tmp_path) is False


def test_生成器を作ると_ClaudeのSDKを読み込む(tmp_path: Path) -> None:
    assert sdk_loaded_after(MAKE_GENERATOR, tmp_path) is True
