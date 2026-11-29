"""The polkit rule the gateway's time zone button needs: exactly these grants, for ubuntu only. Needs node."""
import itertools
import json
import subprocess
from pathlib import Path

RULE = Path(__file__).with_name('50-thinksmart-timezone.rules')

USERS = ['ubuntu', 'root', 'kiosk', 'nobody']
ACTIONS = ['org.freedesktop.timedate1.set-timezone', 'org.freedesktop.timedate1.set-time',
           'org.freedesktop.timedate1.set-ntp', 'org.freedesktop.systemd1.manage-units',
           'org.freedesktop.systemd1.manage-unit-files', 'org.freedesktop.login1.reboot']
VERBS = ['restart', 'start', 'stop', 'reload', 'try-restart', 'reload-or-restart', '']
UNITS = ['thinksmart-client.service', 'thinksmart-kiosk.service', 'ssh.service', 'xiaozhi-hub.service',
         'thinksmart-client.service.d', '']


def decide(cases):
    """Run the rule in node with a stub polkit; one answer per (user, action, verb, unit): anything
    but NOT_HANDLED (YES, an AUTH_* prompt, NO) counts as the rule deciding."""
    js = """
const cases = %s; const rules = [];
const polkit = {Result: {YES: 'yes', NO: 'no', NOT_HANDLED: 'nh', AUTH_SELF: 'self', AUTH_SELF_KEEP: 'self',
  AUTH_ADMIN: 'admin', AUTH_ADMIN_KEEP: 'admin'}, addRule: (f) => rules.push(f), log: () => {}, spawn: () => ''};
// like polkitd: rules in order, the first answer that is not NOT_HANDLED decides
const rule = (a, s) => { for (const f of rules) { const r = f(a, s); if (r !== undefined && r !== 'nh') return r; } };
%s
console.log(JSON.stringify(cases.map(([user, id, verb, unit]) =>
  rule({id, lookup: (k) => ({verb, unit})[k]}, {user}) || 'nh')));
""" % (json.dumps(cases), RULE.read_text())
    return json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)


def test_rule_grants_only_the_time_zone_and_two_restarts():
    cases = list(itertools.product(USERS, ACTIONS, VERBS, UNITS))
    granted = {tuple(c) for c, r in zip(cases, decide(cases)) if r != 'nh'}
    expected = {('ubuntu', 'org.freedesktop.timedate1.set-timezone', v, u) for v in VERBS for u in UNITS}
    expected |= {('ubuntu', 'org.freedesktop.systemd1.manage-units', 'try-restart', u)
                 for u in ('thinksmart-client.service', 'thinksmart-kiosk.service')}
    assert granted == expected
    assert set(decide(sorted(expected))) == {'yes'}
