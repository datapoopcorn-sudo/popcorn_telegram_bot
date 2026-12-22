from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse

from api import admin as admin_mod
from api import webhook as webhook_mod


class handler(BaseHTTPRequestHandler):
    def _delegate(self, method_name: str):
        path = urlparse(self.path).path or "/"
        target_cls = admin_mod.handler if path.startswith("/api/admin") else webhook_mod.handler
        inst = target_cls.__new__(target_cls)
        inst.request = self.request
        inst.client_address = self.client_address
        inst.server = self.server
        inst.rfile = self.rfile
        inst.wfile = self.wfile
        inst.raw_requestline = self.raw_requestline
        inst.requestline = self.requestline
        inst.command = self.command
        inst.path = self.path
        inst.request_version = self.request_version
        inst.headers = self.headers
        getattr(inst, method_name)()

    def do_GET(self):
        self._delegate("do_GET")

    def do_POST(self):
        self._delegate("do_POST")

    def do_OPTIONS(self):
        self._delegate("do_OPTIONS")
