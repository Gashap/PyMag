from contextlib import contextmanager
from inspect import getattr_static
from types import MemberDescriptorType


# Задание 1
@contextmanager
def temporary_attrs(obj, **changes):
    saved = []
    missing = object()
    try:
        for name, value in changes.items():
            # Для слотов значение хранится отдельно от __dict__
            descriptor = getattr_static(type(obj), name, missing)
            if isinstance(descriptor, MemberDescriptorType):
                old = getattr(obj, name, missing)
            else:
                old = getattr(obj, '__dict__', {}).get(name, missing)
            setattr(obj, name, value)
            saved.append((name, old))
        yield obj
    finally:
        for name, old in reversed(saved):
            if old is missing:
                delattr(obj, name)
            else:
                setattr(obj, name, old)
                

class Settings:
    debug = False

    def __init__(self):
        self.timeout = 10


s = Settings()
with temporary_attrs(s, timeout=1, debug=True, region='eu') as current:
    assert current is s
    assert (s.timeout, s.debug, s.region) == (1, True, 'eu')

assert s.timeout == 10
assert s.debug is False
assert not hasattr(s, 'region')
assert 'debug' not in vars(s)

try:
    with temporary_attrs(s, timeout=0):
        raise RuntimeError('упали')
except RuntimeError:
    pass
assert s.timeout == 10


class Slotted:
    __slots__ = ('a',)

    def __init__(self):
        self.a = 1


sl = Slotted()
try:
    with temporary_attrs(sl, a=2, b=3):
        assert False, 'тело не должно выполниться'
except AttributeError:
    pass
assert sl.a == 1
print('задание 1: OK')


# Задание 2
class EditableText:
    def __init__(self, text):
        self.text = text
        self.lock_depth = 0

    def replace(self, old, new):
        if self.lock_depth > 0:
            raise RuntimeError('документ заблокирован')
        self.text = self.text.replace(old, new)

    @contextmanager
    def locked(self):
        self.lock_depth += 1
        try:
            yield self
        finally:
            self.lock_depth -= 1


doc = EditableText('кот и котенок')
doc.replace('кот', 'пёс')
assert doc.text == 'пёс и пёсенок'

try:
    with doc.locked() as current:
        assert current is doc
        doc.replace('пёс', 'кот')
    assert False, 'ожидали RuntimeError'
except RuntimeError as e:
    assert str(e) == 'документ заблокирован'

assert doc.text == 'пёс и пёсенок'
doc.replace('пёс', 'кот')
assert doc.text == 'кот и котенок'

try:
    with doc.locked():
        raise ValueError('ошибка в другом коде')
except ValueError:
    pass
doc.replace('котенок', 'щенок')
assert doc.text == 'кот и щенок'
print('задание 2: OK')


# Задание 3. Вложенные блокировки
doc = EditableText('привет')
with doc.locked():
    with doc.locked():
        assert doc.lock_depth == 2
    assert doc.lock_depth == 1
    try:
        doc.replace('привет', 'пока')
    except RuntimeError as e:
        assert str(e) == 'документ заблокирован'
    else:
        assert False, 'документ должен быть заблокирован'

assert doc.lock_depth == 0
doc.replace('привет', 'пока')
assert doc.text == 'пока'
print('задание 3: OK')
