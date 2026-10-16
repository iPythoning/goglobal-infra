"""Group-name lookup shared by the scripts: names come from answers.yaml (group_names), never hard-coded.
Default file: templates/answers.example.yaml. Override with --answers or env GGPR_ANSWERS."""
import os
try:
    import yaml
except ImportError:
    yaml = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ANSWERS = os.path.join(ROOT, "templates", "answers.example.yaml")

def load(path=None):
    path = path or os.environ.get("GGPR_ANSWERS") or DEFAULT_ANSWERS
    a = yaml.safe_load(open(path, encoding="utf-8")) or {}
    a.setdefault("group_names", {}); a.setdefault("constraints", {})
    return a
