"""Optional read-only MCP access to an already-running local library."""
import argparse
import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def make_server(library, origin):
    from mcp.server.fastmcp import FastMCP
    parsed = urlsplit(origin)
    if parsed.scheme!='http' or parsed.hostname not in ('127.0.0.1','localhost','::1') or parsed.path or parsed.query or parsed.fragment or parsed.username:
        raise ValueError('Use a loopback HTTP origin.')
    if library not in ('irl','vrl'): raise ValueError('Unknown library.')
    server = FastMCP(library+'-read-only')
    opener = build_opener(NoRedirect())
    prefix = '/irl/api/v1/' if library=='irl' else '/api/v1/'

    def get(path, params=None):
        url = origin + prefix + path + ('?'+urlencode(params) if params else '')
        with opener.open(url,timeout=30) as response:
            return json.load(response)

    def asset_id(ident):
        if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',ident):
            raise ValueError('Invalid asset ID.')
        return ident

    @server.tool()
    def search(query: str = '', limit: int = 30, offset: int = 0) -> dict:
        """Search catalogue metadata. Results are paginated."""
        return get('assets',{'q':query[:300],'limit':min(100,max(1,limit)),'offset':max(0,offset)})

    @server.tool()
    def asset(ident: str) -> dict:
        """Read one catalogue record and its provenance."""
        return get('assets/'+asset_id(ident))

    @server.tool()
    def operations() -> object:
        """Read current library operation snapshots."""
        return get('operations')

    if library=='irl':
        @server.tool()
        def summary() -> dict:
            """Read the inbox workflow summary."""
            return get('summary')

        @server.tool()
        def filing_plan(ident: str) -> dict:
            """Preview an inbox filing destination. Does not file or modify the image."""
            return get('assets/'+asset_id(ident)+'/filing-plan')
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--library',choices=['irl','vrl'],required=True)
    parser.add_argument('--origin',required=True,help='Loopback HTTP origin of the running library')
    args = parser.parse_args()
    make_server(args.library,args.origin.rstrip('/')).run(transport='stdio')
