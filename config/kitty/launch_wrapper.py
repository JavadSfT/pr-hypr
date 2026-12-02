"""Add the VOID introduction to default Kitty shells."""
from pathlib import Path


def prefix_for_launch(context):
    if context.is_default_shell and context.env.get('PR_HYPR_FASTFETCH') != '0':
        script = Path(__file__).with_name('void-start.sh')
        return ['/bin/bash', str(script)]
    return None
