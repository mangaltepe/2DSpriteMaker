"""Actual container-to-client integration, with isolated temporary host output."""
import asyncio
import json
import os
import tempfile
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    with tempfile.TemporaryDirectory() as root:
        params = StdioServerParameters(command="docker", args=[
            "run", "--rm", "-i", "--network", "none", "--read-only",
            "--tmpfs", "/tmp", "--user", f"{os.getuid()}:{os.getgid()}",
            "--mount", f"type=bind,source={root},target=/assets",
            "pixelasset-mcp:test"])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {"list_assets","inspect_asset","review_asset","create_character","render_animation","render_effect","preview_asset"} <= {t.name for t in tools.tools}, tools
                c = await session.call_tool("create_character", {"name":"Docker mage","size":64})
                assert not c.isError, c
                character = c.structuredContent["asset_id"]
                assert (Path(root)/character/"character.json").is_file()
                animation = await session.call_tool("render_animation", {"asset_id":character,"frames":4,"size":64})
                assert not animation.isError, animation
                a = animation.structuredContent["asset_id"]
                metadata = json.loads((Path(root)/a/"animation.json").read_text())
                assert metadata["frame_count"] == 4
                effect = await session.call_tool("render_effect", {"kind":"lightning","frames":5,"size":64})
                assert not effect.isError, effect
                e = effect.structuredContent["asset_id"]
                preview = await session.call_tool("preview_asset", {"asset_id":e,"sheet":True})
                assert not preview.isError and any(c.type=="image" for c in preview.content), preview
                invalid = await session.call_tool("inspect_character", {"asset_id":"../etc"})
                assert invalid.isError, invalid
                print("PASS: tools, character DNA, animation, effect, PNG content, host output, invalid path")

if __name__ == "__main__":
    asyncio.run(main())
