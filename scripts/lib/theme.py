"""Theme discovery, semantic token validation and plain-text message catalogs."""
import json
import re
import unicodedata

NAME = r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*'
COLORS = tuple('background surface elevated_surface foreground muted_foreground primary_accent secondary_accent warning error success border active_border inactive_border'.split())


def theme_directory(root, name='void'):
    if name != 'void':
        raise ValueError(f'Unknown theme: {name}; this project ships VOID')
    directory = root / 'themes/default'
    if directory.parent.is_symlink() or directory.is_symlink() or not directory.is_dir():
        raise ValueError('Missing or unsafe VOID theme directory')
    return directory


def read_object(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Missing or unsafe theme input: {path}')
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'Expected a JSON object: {path}')
    return data


def theme_tokens(root, name):
    tokens = read_object(theme_directory(root, name) / 'theme.conf')
    if set(tokens) != set(COLORS) | {'opacity', 'glass_opacity', 'corner_radius', 'font_family', 'font_size'}:
        raise ValueError('Theme token set mismatch')
    for key in COLORS:
        if not isinstance(tokens[key], str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', tokens[key]):
            raise ValueError(f'Invalid color: {key}')
    for key in ('opacity', 'glass_opacity'):
        if type(tokens[key]) not in (int, float) or not 0 < tokens[key] <= 1:
            raise ValueError(f'Invalid {key}')
    if type(tokens['corner_radius']) is not int or not 0 <= tokens['corner_radius'] <= 30:
        raise ValueError('Invalid radius')
    if type(tokens['font_size']) is not int or not 6 <= tokens['font_size'] <= 40:
        raise ValueError('Invalid font size')
    if not isinstance(tokens['font_family'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 -]*', tokens['font_family']):
        raise ValueError('Invalid font family')
    return tokens


def validate_messages(categories, path):
    for category, entries in categories.items():
        if not re.fullmatch(r'[a-z]+(?:_[a-z]+)*', category) or not isinstance(entries, list):
            raise ValueError(f'Invalid message category in {path}: {category}')
        if any(not isinstance(line, str) or not line or line.strip() != line or len(line) > 160
               or any((unicodedata.category(char).startswith('C') and char not in '\u200c\u200d')
                      or char in '\u2028\u2029' for char in line)
               for line in entries):
            raise ValueError(f'Invalid message in {path}: {category}')


def message_catalog(root, name, locale='en'):
    directory = root / 'themes/messages'
    if directory.is_symlink() or not re.fullmatch(NAME, locale):
        raise ValueError('Unsafe message locale')
    default = directory / 'en.json'
    categories = read_object(default)
    validate_messages(categories, default)
    if not {'boot', 'login', 'launcher', 'lock', 'terminal', 'notification', 'logout'} <= categories.keys():
        raise ValueError(f'Missing desktop message categories in {default}')
    override = theme_directory(root, name) / 'messages.json'
    enabled = True
    if override.exists() or override.is_symlink():
        settings = read_object(override)
        if set(settings) - {'enabled', 'categories'}:
            raise ValueError(f'Unknown message setting in {override}')
        enabled = settings.get('enabled', True)
        overrides = settings.get('categories', {})
        if type(enabled) is not bool or not isinstance(overrides, dict) or set(overrides) - categories.keys():
            raise ValueError(f'Invalid message settings in {override}')
        validate_messages(overrides, override)
        categories.update(overrides)
    if locale != 'en':
        path = directory / (locale + '.json')
        translated = read_object(path)
        if set(translated) - categories.keys():
            raise ValueError(f'Unknown message category in {path}')
        validate_messages(translated, path)
        categories = {
            category: translated.get(category, entries) if entries else []
            for category, entries in categories.items()
        }
    return categories if enabled else dict.fromkeys(categories, ())


def native_messages(categories):
    values = {}
    for category, default in (('launcher', 'Search applications...'), ('lock', ''), ('login', 'Sign in'), ('boot', 'Starting the system')):
        lines = categories[category]
        if category != 'login' and lines and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .,!?'-]*", lines[0]):
            raise ValueError(f'Unsafe native text in message category: {category}')
        values[category + '_message'] = lines[0] if lines else default
    return values


def wallpaper_source(root):
    path = theme_directory(root) / 'wallpaper.png'
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'Missing or unsafe VOID wallpaper: {path}')
    return path
