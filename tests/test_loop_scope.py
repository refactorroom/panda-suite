import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_migration(self):
        deps = {'expand': (), 'migrate': ('expand',), 'contract': ('migrate',), 'other': ()}
        grant = ('task', 'spec', 'plan')
        ready = lambda **kw: c.eligible(deps, ['expand'], grant, **kw)
        args = dict(clear=True, baseline=True, gate1=grant[:2], gate2=grant)
        self.assertEqual(ready(**args), ['migrate', 'other'])
        for key, value in [('clear', False), ('baseline', False), ('gate1', None),
                           ('gate2', None), ('gate2', (*grant[:2], 'old'))]:
            self.assertFalse(ready(**(args | {key: value})))
        step = 'contract after migration'
        self.assertEqual(c.skip(step, 'deferred'), (step, 'deferred'))
        with self.assertRaises(ValueError):
            c.skip(step, '')
