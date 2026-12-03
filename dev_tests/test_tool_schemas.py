"""tool_schemas <-> agent_tools: every tool schema is unique and matches a
real TOOL_FUNCTIONS entry by name.

(tool_schemas.py is pure declarative data -- it has no build_tool_schemas
or TOOL_SPECS anymore; the two tests that monkeypatched those removed
names were dropped with the API they tested.)

Run: python dev_tests/test_tool_schemas.py
"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import agent_tools  # noqa: E402


class ToolSchemaTests(unittest.TestCase):
    def test_every_tool_function_has_exactly_one_schema(self):
        names = [s["function"]["name"] for s in agent_tools.TOOL_SCHEMAS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), set(agent_tools.TOOL_FUNCTIONS))

if __name__ == "__main__":
    unittest.main(verbosity=2)
