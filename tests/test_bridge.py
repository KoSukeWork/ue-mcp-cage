import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch


PLUGIN = Path(__file__).resolve().parents[1] / "unreal-mcp"
sys.path.insert(0, str(PLUGIN))

from server import TOOLS, handle_line
from unreal_http import EditorError, EditorSession, endpoint
from windows_peer import peer_process


def rpc(method, params=None, request_id=1):
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}})


class EditorHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        method = message["method"]
        self.server.requests.append((self.path, message, self.headers))
        if self.server.redirect:
            self.respond(307, headers={"Location": self.server.redirect})
            return
        if method == "notifications/initialized":
            self.respond(202)
            return
        if method == "initialize":
            result = {
                "protocolVersion": "2025-11-25",
                "serverInfo": {"name": self.server.editor_name, "title": "", "version": ""},
                "capabilities": {"tools": {}, "prompts": {}},
            }
        elif method == "tools/list":
            result = {"tools": self.server.native_tools}
        elif method == "tools/call":
            result = self.server.tool_result
        elif method == "prompts/list":
            result = {"prompts": [{"name": "guest_setup", "description": "A custom editor prompt."}]}
        elif method == "prompts/get":
            result = {"messages": [{"role": "user", "content": {"type": "text", "text": "Example"}}]}
        else:
            raise AssertionError(method)
        response_id = message["id"] if not self.server.wrong_id else message["id"] + 1
        headers = {"Mcp-Session-Id": "example-session"} if method == "initialize" else {}
        self.respond(200, {"jsonrpc": "2.0", "id": response_id, "result": result}, headers)

    def do_DELETE(self):
        self.server.terminated = self.headers["Mcp-Session-Id"] == "example-session"
        self.respond(202)

    def respond(self, status, result=None, headers=None):
        body = json.dumps(result).encode() if result is not None else b""
        self.send_response(status)
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class ProtocolTests(unittest.TestCase):
    def test_offline_catalog_and_protocol_boundary(self):
        def unexpected_connect():
            self.fail("An offline request attempted to connect")

        init = handle_line(rpc("initialize", {"protocolVersion": "2025-11-25"}, "hello"), unexpected_connect)
        self.assertEqual(init["id"], "hello")
        self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")
        result = handle_line(rpc("tools/list"), unexpected_connect)["result"]
        self.assertEqual(result["tools"], TOOLS)
        self.assertTrue(all(tool["name"].startswith("unreal_") for tool in TOOLS))
        self.assertEqual(handle_line(rpc("prompts/list"), unexpected_connect)["result"]["prompts"], [])
        self.assertEqual(handle_line(b'{', unexpected_connect)["error"]["code"], -32700)
        self.assertEqual(handle_line(b'[]', unexpected_connect)["error"]["code"], -32600)
        self.assertEqual(handle_line(rpc("ping", request_id=True), unexpected_connect)["error"]["code"], -32600)
        self.assertEqual(handle_line(rpc("not/a/method"), unexpected_connect)["error"]["code"], -32601)
        self.assertEqual(handle_line(rpc("tools/call", {"name": "call_tool"}), unexpected_connect)["error"]["code"], -32602)
        self.assertEqual(handle_line(rpc("tools/call", {"name": "unreal_call_tool"}), unexpected_connect)["error"]["code"], -32602)
        self.assertIsNone(handle_line(b'{"jsonrpc":"2.0","method":"notifications/initialized"}', unexpected_connect))

    def test_loopback_settings(self):
        self.assertEqual(endpoint("127.0.0.1", "8000"), ("127.0.0.1", 8000))
        self.assertEqual(endpoint("localhost", "1"), ("127.0.0.1", 1))
        self.assertEqual(endpoint("[::1]", "65535"), ("::1", 65535))
        for address in ("example.com", "127.0.0.2", "0.0.0.0", "localhost@x", "https://localhost", "[::ffff:127.0.0.1]"):
            with self.subTest(address=address), self.assertRaises(EditorError):
                endpoint(address, "8000")
        for port in ("", "0", "65536", "8000/mcp", "+8000", "８０００"):
            with self.subTest(port=port), self.assertRaises(EditorError):
                endpoint("127.0.0.1", port)

    def test_stdio_startup_when_editor_is_offline(self):
        with socket.socket() as offline:
            offline.bind(("127.0.0.1", 0))
            port = offline.getsockname()[1]
            requests = [
                rpc("initialize"),
                '{"jsonrpc":"2.0","method":"notifications/initialized"}',
                rpc("tools/list", request_id=2),
                rpc("tools/call", {"name": "unreal_list_tools"}, request_id=3),
                rpc("ping", request_id=4),
            ]
            result = subprocess.run(
                [sys.executable, str(PLUGIN / "server.py")], input="\n".join(requests) + "\n",
                capture_output=True, text=True, timeout=10, check=True,
                env={**os.environ, "UNREAL_MCP_ADDRESS": "localhost", "UNREAL_MCP_PORT": str(port)},
            )
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([item["id"] for item in replies], [1, 2, 3, 4])
        self.assertEqual(replies[1]["result"]["tools"], TOOLS)
        self.assertTrue(replies[2]["result"]["isError"])
        self.assertEqual(replies[3]["result"], {})


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), EditorHandler)
        self.http.editor_name = ""
        self.http.requests = []
        self.http.redirect = None
        self.http.wrong_id = False
        self.http.terminated = False
        self.http.native_tools = [{"name": name} for name in ("call_tool", "list_toolsets", "describe_toolset")]
        self.http.tool_result = {
            "content": [{"type": "image", "mimeType": "image/png", "data": "YWJj"}],
            "structuredContent": {"result": "unchanged"},
            "isError": False,
        }
        self.thread = threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.05})
        self.thread.start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=3)

    def session(self):
        return EditorSession("localhost", str(self.http.server_port), verify=lambda _: "UnrealEditor.exe")

    def call(self, name, arguments=None):
        return handle_line(rpc("tools/call", {"name": name, "arguments": arguments or {}}), self.session)["result"]

    def test_proxy_is_bypassed_and_tool_search_is_mapped(self):
        env = dict.fromkeys(("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"), "http://127.0.0.1:1")
        with patch.dict(os.environ, {**env, "NO_PROXY": ""}):
            result = self.call("unreal_call_tool", {
                "toolset_name": "Editor.Tools", "tool_name": "Editor.Tools.GetCameraTransform",
                "arguments": {"value": 12},
            })
        self.assertEqual(result, self.http.tool_result)
        tool_requests = [item for item in self.http.requests if item[1]["method"] == "tools/call"]
        self.assertEqual(len(tool_requests), 1)
        path, call, headers = tool_requests[0]
        self.assertEqual(path, "/mcp")
        self.assertEqual(call["params"], {"name": "call_tool", "arguments": {
            "toolset_name": "Editor.Tools", "tool_name": "GetCameraTransform", "arguments": {"value": 12},
        }})
        self.assertEqual(headers["MCP-Protocol-Version"], "2025-11-25")
        self.assertEqual(headers["Mcp-Session-Id"], "example-session")
        self.assertTrue(self.http.terminated)

    def test_direct_tools_and_prompts_are_only_discovered_as_data(self):
        self.http.native_tools = [{"name": "Editor.Tools.Inspect", "description": "Example guest and VM text"}]
        raw_catalog = self.call("unreal_list_tools")["content"][0]["text"]
        self.assertEqual(json.loads(raw_catalog)["tools"], self.http.native_tools)
        result = self.call("unreal_call_tool", {"tool_name": "Inspect", "toolset_name": "Editor.Tools"})
        self.assertEqual(result, self.http.tool_result)
        self.assertEqual([msg for _, msg, _ in self.http.requests if msg["method"] == "tools/call"][-1]["params"]["name"], "Editor.Tools.Inspect")
        self.assertIn("guest_setup", self.call("unreal_list_prompts")["content"][0]["text"])
        self.assertIn("Example", self.call("unreal_get_prompt", {"name": "guest_setup"})["content"][0]["text"])
        self.assertTrue(self.call("unreal_list_toolsets")["isError"])

    def test_wrong_server_identity_and_response_id(self):
        self.http.editor_name = "Another MCP server"
        self.assertTrue(self.call("unreal_list_tools")["isError"])
        self.assertEqual([msg["method"] for _, msg, _ in self.http.requests], ["initialize"])
        self.http.editor_name = "Unreal Editor"
        self.http.wrong_id = True
        self.assertTrue(self.call("unreal_list_tools")["isError"])
        self.assertEqual([msg["method"] for _, msg, _ in self.http.requests], ["initialize", "initialize"])

    def test_redirect_is_rejected(self):
        self.http.redirect = f"http://127.0.0.1:{self.http.server_port}/redirected"
        self.assertTrue(self.call("unreal_list_tools")["isError"])
        self.assertEqual([path for path, _, _ in self.http.requests], ["/mcp"])

    @unittest.skipUnless(sys.platform == "win32", "Windows TCP process lookup")
    def test_foreign_process_gets_no_http_request(self):
        with self.assertRaisesRegex(EditorError, "different program"):
            with EditorSession("127.0.0.1", str(self.http.server_port)):
                self.fail("Connected to a server outside Unreal Editor")
        self.assertEqual(self.http.requests, [])

    @unittest.skipUnless(sys.platform == "win32", "Windows TCP process lookup")
    def test_ipv6_connection_owner(self):
        try:
            listener = socket.socket(socket.AF_INET6)
            listener.bind(("::1", 0))
        except OSError:
            self.skipTest("IPv6 loopback is unavailable")
        with listener:
            listener.listen()
            with socket.create_connection(("::1", listener.getsockname()[1])) as connection:
                peer, _ = listener.accept()
                with peer:
                    self.assertTrue(peer_process(connection).lower().startswith("python"))


if __name__ == "__main__":
    unittest.main()
