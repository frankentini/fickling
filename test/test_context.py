import _pickle
import io
import pickle
import unittest

from fickling.analysis import Severity
from fickling.context import FicklingContextManager, check_safety
from fickling.exception import UnsafeFileError


class Payload:
    """Unsafe payload that would execute os.system if deserialized without checks."""

    def __reduce__(self):
        import os

        return (os.system, ("echo 'should be blocked'",))


class TestFicklingContextManager(unittest.TestCase):
    """Tests for FicklingContextManager addressing issue #241."""

    def _original_refs(self):
        """Capture current pickle API references."""
        return {
            "pickle.load": pickle.load,
            "pickle.loads": pickle.loads,
            "pickle.Unpickler": pickle.Unpickler,
            "_pickle.load": _pickle.load,
            "_pickle.loads": _pickle.loads,
            "_pickle.Unpickler": _pickle.Unpickler,
        }

    def test_all_apis_restored_on_exit(self):
        """__exit__ must restore all APIs patched by __enter__, not just pickle.load."""
        before = self._original_refs()

        with FicklingContextManager():
            pass

        after = self._original_refs()
        for name in before:
            self.assertIs(
                before[name],
                after[name],
                f"{name} was not restored after context manager exit",
            )

    def test_all_entry_points_hooked_inside_context(self):
        """All pickle entry points should be intercepted inside the context manager."""
        unsafe_data = pickle.dumps(Payload())

        with FicklingContextManager():
            cases = {
                "pickle.load": lambda: pickle.load(io.BytesIO(unsafe_data)),
                "pickle.loads": lambda: pickle.loads(unsafe_data),
                "_pickle.load": lambda: _pickle.load(io.BytesIO(unsafe_data)),
                "_pickle.loads": lambda: _pickle.loads(unsafe_data),
            }
            for name, call in cases.items():
                with self.subTest(entry_point=name):
                    with self.assertRaises(
                        UnsafeFileError, msg=f"{name} was not intercepted"
                    ):
                        call()

    def test_safe_data_loads_inside_context(self):
        """Safe pickle data should load successfully inside the context manager."""
        safe_data = pickle.dumps([1, 2, 3])

        with FicklingContextManager():
            result = pickle.loads(safe_data)
            self.assertEqual(result, [1, 2, 3])

            result2 = pickle.load(io.BytesIO(safe_data))
            self.assertEqual(result2, [1, 2, 3])

    def test_preserves_pre_existing_hooks(self):
        """Context manager should restore to pre-enter state, not original pickle APIs.

        This ensures it plays nicely with other monkey-patching (e.g., ML hooks).
        """
        sentinel_load = lambda f, *a, **kw: "sentinel"  # noqa: E731
        pickle.load = sentinel_load

        try:
            with FicklingContextManager():
                # Inside context, our hooks are active (not the sentinel)
                self.assertIsNot(pickle.load, sentinel_load)

            # After exit, the sentinel should be restored
            self.assertIs(pickle.load, sentinel_load)
        finally:
            # Clean up: restore real pickle.load
            pickle.load = _pickle.load

    def test_check_safety_returns_context_manager(self):
        """check_safety() should return a FicklingContextManager instance."""
        cm = check_safety()
        self.assertIsInstance(cm, FicklingContextManager)

    def test_nested_context_managers(self):
        """Nested context managers should each properly save and restore state."""
        before = self._original_refs()

        with FicklingContextManager():
            mid = self._original_refs()
            with FicklingContextManager():
                pass
            # After inner exit, should restore to the inner context's pre-enter state
            after_inner = self._original_refs()
            for name in mid:
                self.assertIs(
                    mid[name],
                    after_inner[name],
                    f"{name} not properly restored after inner context exit",
                )

        after = self._original_refs()
        for name in before:
            self.assertIs(
                before[name],
                after[name],
                f"{name} not properly restored after outer context exit",
            )


if __name__ == "__main__":
    unittest.main()
