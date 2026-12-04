import asyncio
import importlib.util
import unittest

from engram.interfaces.mcp_http import _token_ok


class TokenTest(unittest.TestCase):
    def test_bearer_and_bare_tokens(self):
        self.assertTrue(_token_ok("Bearer secret", "secret"))
        self.assertTrue(_token_ok("secret", "secret"))
        self.assertFalse(_token_ok("", "secret"))
        self.assertFalse(_token_ok("Bearer other", "secret"))


@unittest.skipUnless(importlib.util.find_spec("mcp"), "mcp extra is not installed")
class ServerTest(unittest.TestCase):
    def test_http_server_is_read_only(self):
        from engram.interfaces.mcp import build_server

        server = build_server(allow_write=False, transport="http")
        tools = asyncio.run(server.list_tools())
        names = {tool.name for tool in tools}

        self.assertIn("search_notes", names)
        self.assertIn("read_note", names)
        self.assertIn("recall_memory", names)
        self.assertIn("remember_memory", names)
        self.assertIn("propose_note", names)
        self.assertIn("propose_forget_memory", names)
        self.assertIn("platform_contract", names)
        self.assertNotIn("write_note", names)

    def test_read_scope_removes_the_proposal_tool(self):
        from engram.interfaces.mcp import build_server

        server = build_server(
            allow_write=False, transport="http", scopes={"read"}
        )
        tools = asyncio.run(server.list_tools())
        names = {tool.name for tool in tools}

        self.assertIn("search_notes", names)
        self.assertIn("recall_memory", names)
        self.assertNotIn("propose_note", names)
        self.assertNotIn("remember_memory", names)
        self.assertNotIn("propose_forget_memory", names)
        self.assertNotIn("write_note", names)

    def test_local_server_keeps_write_note(self):
        from engram.interfaces.mcp import build_server

        server = build_server(allow_write=True, transport="stdio")
        tools = asyncio.run(server.list_tools())
        names = {tool.name for tool in tools}

        self.assertIn("write_note", names)


if __name__ == "__main__":
    unittest.main()
