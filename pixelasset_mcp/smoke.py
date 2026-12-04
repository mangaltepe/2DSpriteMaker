"""Exercise actual stdio tool discovery and calls with the official v1 SDK."""
import asyncio
import os
import sys
import tempfile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    with tempfile.TemporaryDirectory() as root:
        params=StdioServerParameters(command=sys.executable,args=["-m","pixelasset_mcp.server"],
            env={**os.environ,"PIXELASSET_OUTPUT":root})
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                tools=await session.list_tools()
                names={tool.name for tool in tools.tools}
                assert {"create_character","render_animation","render_effect","preview_asset"} <= names
                for tool in tools.tools:
                    if tool.name in {"create_character","edit_character","render_animation","render_effect"}:
                        assert tool.outputSchema, f"Missing output schema: {tool.name}"
                result=await session.call_tool("render_effect",{"kind":"fire","frames":5,"size":64})
                assert not result.isError,result
                payload=result.structuredContent
                assert payload and payload["asset_id"],result
                image=await session.call_tool("preview_asset",{"asset_id":payload["asset_id"]})
                assert not image.isError and any(c.type=="image" for c in image.content),image
                print("MCP stdio discovery, effect render and image response passed")
if __name__=="__main__":
    asyncio.run(main())
