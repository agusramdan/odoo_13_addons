"""Offline binding check; this module cannot authorize or execute UAT.

The caller must be a trusted operator who independently verifies the owner's
explicit current decision. Same-UID processes and Docker administrators are
inside the operational trust boundary, not constrained by this check.
"""
import re


def prepare(binding, verify_owner_decision, runner):
    """Compare the verified decision with the proposed and runner bindings.

    A matching result is necessary but not sufficient for execution: history,
    ledger generation, coverage, dependencies and images remain unverified.
    """
    if not isinstance(binding, dict) or not isinstance(runner, dict):
        raise ValueError('invalid binding')
    binding = dict(binding)
    runner = dict(runner)
    task, candidate = binding.get('task'), binding.get('candidate')
    ledger, maximum = binding.get('ledger'), binding.get('max_attempts')
    if (set(binding) != {'task', 'candidate', 'ledger', 'max_attempts'}
            or type(task) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', task)
            or type(candidate) is not str or not re.fullmatch(r'[0-9a-f]{64}', candidate)
            or type(ledger) is not str or not ledger.startswith('/') or '\x00' in ledger
            or any(part in ('', '.', '..') for part in ledger.split('/')[1:])
            or type(maximum) is not int or maximum < 1):
        raise ValueError('invalid binding')
    decision = verify_owner_decision()
    if (type(decision) is not dict or decision.keys() != binding.keys()
            or any(type(decision[key]) is not type(value) or decision[key] != value
                   for key, value in binding.items())):
        raise ValueError('owner decision not verified for binding')
    if any(type(runner.get(key)) is not type(value) or runner.get(key) != value
           for key, value in (('task_id', task), ('manifest_sha256', candidate),
                              ('ledger', ledger), ('max_attempts', maximum))):
        raise ValueError('runner binding mismatch')
    return dict(binding)
