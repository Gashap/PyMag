class ConfigError(Exception):
    pass


class ConfigNotFoundError(ConfigError, FileNotFoundError):
    def __init__(self, path):
        self.path = path
        super().__init__(f'Файл конфигурации не найден: {path}')


class ConfigSyntaxError(ConfigError):
    def __init__(self, lineno, line):
        self.lineno = lineno
        self.line = line
        super().__init__(f'Ошибка в строке {lineno}: {line}')


class MissingKeyError(ConfigError):
    def __init__(self, key):
        self.key = key
        super().__init__(f'Нет обязательного ключа {key!r}')


class InvalidValueError(ConfigError, ValueError):
    def __init__(self, key, value, expected):
        self.key = key
        self.value = value
        self.expected = expected
        super().__init__(f'Ключ {key!r}: {value!r} нельзя привести к {expected.__name__}')


def _parse_bool(value):
    value = value.lower()
    if value in ('true', 'yes', '1'):
        return True
    if value in ('false', 'no', '0'):
        return False
    raise ValueError(f'Неизвестное значение bool: {value!r}')


def _open_config(path):
    try:
        return open(path, encoding='utf-8')
    except FileNotFoundError as e:
        raise ConfigNotFoundError(path) from e


def _convert_value(key, value, expected):
    try:
        if expected is bool:
            return _parse_bool(value)
        return expected(value)
    except Exception as e:
        raise InvalidValueError(key, value, expected) from e


def load_config(path, schema, strict=True):
    errors = []

    try:
        file = _open_config(path)
    except ConfigNotFoundError as e:
        if strict:
            raise
        raise ExceptionGroup('Ошибки конфигурации', [e])

    values = {}
    with file:
        for lineno, text in enumerate(file, 1):
            line = text.strip()
            if not line or line.startswith('#'):
                continue

            key, equals, value = line.partition('=')
            key = key.strip()
            if not equals or not key:
                error = ConfigSyntaxError(lineno, line)
                if strict:
                    raise error
                errors.append(error)
                continue

            if key in schema:
                values[key] = value.strip()

    result = {}
    for key, expected in schema.items():
        if key not in values:
            error = MissingKeyError(key)
            if strict:
                raise error
            errors.append(error)
            continue

        try:
            result[key] = _convert_value(key, values[key], expected)
        except InvalidValueError as e:
            if strict:
                raise
            errors.append(e)

    if errors:
        raise ExceptionGroup('Ошибки конфигурации', errors)
    return result


if __name__ == '__main__':
    from contextlib import chdir
    from pathlib import Path
    from tempfile import TemporaryDirectory

    assert '[Errno 2]' in str(OSError(2, 'Файл не найден'))
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        with chdir(folder):
            SCHEMA = {'host': str, 'port': int, 'debug': bool, 'timeout': float}

            with open('good.cfg', 'w', encoding='utf-8') as f:
                f.write('# сервер\nhost = localhost\nport = 8080\n\ndebug = yes\ntimeout = 2.5\nextra = ignored\n')
            assert load_config('good.cfg', SCHEMA) == {
                'host': 'localhost', 'port': 8080, 'debug': True, 'timeout': 2.5}

            try:
                load_config('nope.cfg', SCHEMA)
                assert False
            except ConfigNotFoundError as e:
                assert isinstance(e, FileNotFoundError) and isinstance(e, ConfigError)
                assert isinstance(e.__cause__, FileNotFoundError) and 'nope.cfg' in str(e)

            with open('bad.cfg', 'w', encoding='utf-8') as f:
                f.write('host = localhost\nport = eighty\nэто не строка конфига\ndebug = maybe\n')
            try:
                load_config('bad.cfg', SCHEMA)
                assert False
            except ConfigSyntaxError as e:
                assert (e.lineno, e.line) == (3, 'это не строка конфига')

            with open('bad2.cfg', 'w', encoding='utf-8') as f:
                f.write('host = localhost\nport = eighty\ndebug = no\n')
            try:
                load_config('bad2.cfg', SCHEMA)
                assert False
            except InvalidValueError as e:
                assert (e.key, e.value, e.expected) == ('port', 'eighty', int)
                assert isinstance(e.__cause__, ValueError) and isinstance(e, ValueError)

            with open('bad3.cfg', 'w', encoding='utf-8') as f:
                f.write('host = localhost\nport = 80\ndebug = no\n')
            try:
                load_config('bad3.cfg', SCHEMA)
                assert False
            except MissingKeyError as e:
                assert e.key == 'timeout'

            caught = []
            try:
                load_config('bad.cfg', SCHEMA, strict=False)
            except* ConfigSyntaxError as eg:
                caught.append(('syntax', [e.lineno for e in eg.exceptions]))
            except* InvalidValueError as eg:
                caught.append(('value', sorted(e.key for e in eg.exceptions)))
            except* MissingKeyError as eg:
                caught.append(('missing', [e.key for e in eg.exceptions]))
            assert sorted(caught) == [('missing', ['timeout']), ('syntax', [3]), ('value', ['debug', 'port'])]

        path = folder / 'extra.cfg'
        path.write_text('url = a=b\nenabled = FaLsE\n', encoding='utf-8')
        assert load_config(path, {'url': str, 'enabled': bool}) == {
            'url': 'a=b', 'enabled': False
        }

        path.write_text('  = empty\n', encoding='utf-8')
        try:
            load_config(path, {})
            assert False
        except ConfigSyntaxError as e:
            assert (e.lineno, e.line) == (1, '= empty')

        path.write_text('second = no\nfirst = bad\n', encoding='utf-8')
        try:
            load_config(path, {'first': int, 'second': int})
            assert False
        except InvalidValueError as e:
            assert e.key == 'first'

        try:
            load_config(folder / 'nope.cfg', {}, strict=False)
            assert False
        except* ConfigNotFoundError as group:
            assert len(group.exceptions) == 1
            assert isinstance(group.exceptions[0].__cause__, FileNotFoundError)
