import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_release_is_separate(self):
        self.assertEqual(c.handover('READY', ['notes']), ('READY', ['notes'], 'NO_DEPLOY'))
        self.assertEqual(c.route(None, 'feature'), 'standalone')

    def test_release_checklist_cannot_select_an_owner_or_grant_publication(self):
        from pathlib import Path
        import runpy
        api = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                 "skills/panda-lead/scripts/playbooks.py"))
        args = ("panda-lead", "Release", "release@rc1")
        pin = api["select"](*args)
        events, checked = [pin], {}
        for i, label in enumerate(pin["checkpoints"], 1):
            events.append({"step": i, "evidence": f"receipt-{i}"})
            checked[args[2], args[1], pin["sha256"], label] = f"receipt-{i}"
        for selected, authorized in [(False, False), (True, False), (False, True),
                                     (True, "yes"), (True, True)]:
            state = api["replay"](*args, events, verified=checked, craft_required=False,
                                  release_selected=selected, publication_authorized=authorized)
            self.assertEqual(set(state), {"cursor", "tasks"})
            if selected is True and authorized is True:
                self.assertIsNone(state["cursor"])
            else:
                self.assertEqual(state["cursor"], 3)
                self.assertEqual(state["tasks"][2]["text"], "Require explicit release handoff")
                self.assertTrue(all(row["status"] == "pending" for row in state["tasks"][3:]))
        self.assertEqual(c.handover("READY", events)[-1], "NO_DEPLOY")

    def test_ui_handoff_keeps_only_current_capture_pairs(self):
        scope = dict(workflowId='form', sliceId='ui', revision='r2', spec='s',
                     plan='p', environment='chrome', policy='review')
        event = dict(scope, loopId='l', attemptIds=['retry'], status='OBSERVING')
        required = {'form': {'rendered', 'accessibility'}}
        for revision, expected in [('r1', 'BLOCKED'), ('r2', 'ACCEPTED')]:
            owner, refs = c.handoff(['craft'], {'rendered': revision, 'accessibility': 'r2'}, 'r2')
            self.assertEqual(owner, 'craft')
            seen = dict(scope, grants=True, independent=True, ordered=True,
                        current=True, critical=False, results={'form': dict.fromkeys(refs, 'PASS')})
            self.assertEqual(c.assess([event], observed=seen, required=required)[0], expected)
