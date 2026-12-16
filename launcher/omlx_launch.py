"""oMLX launcher: serve exposed profiles as '<model>-<profile>' instead of oMLX's native '<model>:<profile>'.

Gives model ids like 'deepseek-v4.1-flash-think' / 'deepseek-v4.1-flash-fast'. The patch is applied in-process
(uvicorn runs in this interpreter), so oMLX's installed files are untouched and an upgrade does not undo it.
If oMLX ever renames the method, this refuses to start rather than silently reverting to ':' names.
Undo: run "omlx serve --headless" directly (names revert to the ":" form).
"""
import sys
from omlx.model_settings import ModelSettingsManager

if not callable(getattr(ModelSettingsManager, "_profile_model_id", None)):
    sys.exit("omlx_launch: ModelSettingsManager._profile_model_id not found; "
             "this oMLX version changed. Update launcher/omlx_launch.py.")


def _profile_model_id(self, model_id: str, api_name: str) -> str:
    return f"{model_id}-{api_name}"


ModelSettingsManager._profile_model_id = _profile_model_id

from omlx.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.argv[0] = "omlx"
    sys.exit(main())
