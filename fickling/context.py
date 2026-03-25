import _pickle
import io
import pickle

import fickling.hook as hook
import fickling.loader as loader
from fickling.analysis import Severity


class FicklingContextManager:
    def __init__(self, max_acceptable_severity=Severity.LIKELY_SAFE):
        self.max_acceptable_severity = max_acceptable_severity
        # Saved state for all patched APIs, captured on __enter__
        self._saved_pickle_load = None
        self._saved_pickle_loads = None
        self._saved_pickle_Unpickler = None
        self._saved__pickle_load = None
        self._saved__pickle_loads = None
        self._saved__pickle_Unpickler = None

    def __enter__(self):
        # Capture current state of all APIs that run_hook() will patch,
        # so we restore to whatever was active before (not just the originals).
        self._saved_pickle_load = pickle.load
        self._saved_pickle_loads = pickle.loads
        self._saved_pickle_Unpickler = pickle.Unpickler
        self._saved__pickle_load = _pickle.load
        self._saved__pickle_loads = _pickle.loads
        self._saved__pickle_Unpickler = _pickle.Unpickler

        # Apply hooks with max_acceptable_severity support
        severity = self.max_acceptable_severity

        def safe_load(file, *args, **kwargs):
            return loader.load(file, *args, max_acceptable_severity=severity, **kwargs)

        def safe_loads(data, *args, **kwargs):
            return loader.loads(data, *args, max_acceptable_severity=severity, **kwargs)

        pickle.load = safe_load
        _pickle.load = safe_load
        pickle.loads = safe_loads
        _pickle.loads = safe_loads
        pickle.Unpickler = hook.FicklingSafetyUnpickler
        _pickle.Unpickler = hook.FicklingSafetyUnpickler

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # Restore all patched APIs to pre-enter state
        pickle.load = self._saved_pickle_load
        pickle.loads = self._saved_pickle_loads
        pickle.Unpickler = self._saved_pickle_Unpickler
        _pickle.load = self._saved__pickle_load
        _pickle.loads = self._saved__pickle_loads
        _pickle.Unpickler = self._saved__pickle_Unpickler


def check_safety():
    return FicklingContextManager()
