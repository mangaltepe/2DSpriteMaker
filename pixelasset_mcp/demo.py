"""A deterministic MCP client scenario, NOT a live LLM evaluation."""
import asyncio
import json
import os
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root = Path(os.environ.get("PIXELASSET_DEMO_OUTPUT", "pixelasset-demo")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    params = StdioServerParameters(command="docker", args=[
        "run","--rm","-i","--network","none","--read-only","--tmpfs","/tmp",
        "--user",f"{os.getuid()}:{os.getgid()}","--mount",f"type=bind,source={root},target=/assets",
        "pixelasset-mcp:test"])
    calls = []
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            prompts = await session.list_prompts()
            assert {"character_workflow","effect_workflow"} <= {p.name for p in prompts.prompts}
            async def call(name, arguments):
                result = await session.call_tool(name,arguments)
                assert not result.isError, (name,result)
                payload = result.structuredContent
                if payload is None:
                    payload = json.loads(next(c.text for c in result.content if c.type=="text"))
                calls.append({"tool":name,"arguments":arguments,"result":payload})
                print("PASS",name)
                return payload
            caps = await call("list_capabilities",{})
            assert "Spell casting" in caps["motion_presets"]
            chars=[]
            for name,build,head,weapon,cloth in [
                ("Crimson Mage","arcanist","hood","staff","#7A283F"),
                ("Ivory Knight","sentinel","visor","sword","#D2C6AE"),
                ("Forest Scout","scout","bare","dagger","#38765C")]:
                c=await call("create_character",{"name":name,"build":build,"headwear":head,
                      "weapon":weapon,"size":96,"colors":{"cloth":cloth,"steel":"#B6C6D5"}})
                chars.append(c)
                await call("review_asset",{"asset_id":c["asset_id"]})
            mage=chars[0]["asset_id"]
            revised=await call("edit_character",{"asset_id":mage,"changes":{"colors":{"lining":"#E3B76B"}}})
            assert revised["asset_id"]!=mage
            await call("inspect_asset",{"asset_id":revised["asset_id"]})
            for preset in ("Relaxed walk","Spell casting"):
                await call("analyze_animation",{"asset_id":mage,"preset":preset})
                anim=await call("render_animation",{"asset_id":mage,"preset":preset,"frames":12,"size":96})
                r=await call("review_asset",{"asset_id":anim["asset_id"]})
                assert r["frames"]==12 and not r["empty_frames"] and r["unique_frames"]>1
                preview=await session.call_tool("preview_asset",{"asset_id":anim["asset_id"],"sheet":True})
                assert not preview.isError and any(c.type=="image" for c in preview.content)
            for kind,color in [("fire","#FF8030"),("lightning","#83BFFF"),("shield","#76D9CB"),("burst","#D4A3FF")]:
                effect=await call("render_effect",{"kind":kind,"color":color,"frames":12,"size":96})
                r=await call("review_asset",{"asset_id":effect["asset_id"]})
                assert r["unique_frames"]>1
            creative=await call("create_design",{"template":0,"size":96,"finish_template":False})
            cid=creative["asset_id"]
            await call("inspect_design",{"asset_id":cid})
            revised=await call("patch_design",{"asset_id":cid,"size":96,"patch":{"materials":{"amethyst":{"color":"#9C67D8","emission":0.4}},"upsert":[{"id":"amethyst-blade","layer":"equipment","attachment":"Rhand","material":"amethyst","geometry":{"op":"extrude","profile":[[-3,-4],[3,-4],[0,14]],"depth":2},"transform":{"translate":[0,7,12]}}]}})
            design_revision_id=revised["asset_id"]
            await call("edit_component",{"asset_id":revised["asset_id"],"component_id":"amethyst-blade","changes":{"transform":{"translate":[0,10,12]}},"size":96})
            image=await session.call_tool("preview_design",{"asset_id":revised["asset_id"],"view":"sheet"})
            assert not image.isError and any(c.type=="image" for c in image.content)
            await call("set_lighting",{"asset_id":revised["asset_id"],"changes":{"rim":0.7},"size":96})
            motion=await call("create_motion",{"asset_id":mage,"preset":"Spell casting","size":96,"art":{"expression":"Powerful"}})
            mid=motion["asset_id"]
            await call("inspect_motion_draft",{"asset_id":mid})
            revised_motion=await call("edit_motion",{"asset_id":mid,"patch":{"score_changes":{"duration":1.5},"art_changes":{"element":"lightning"}},"size":96})
            rid=revised_motion["asset_id"]
            pose=await session.call_tool("preview_motion",{"asset_id":rid,"times":[0,0.3,0.7,1],"size":96,"rig":True})
            assert not pose.isError and any(c.type=="image" for c in pose.content)
            rendered=await call("render_motion",{"asset_id":rid,"frames":12,"size":96})
            await call("review_asset",{"asset_id":rendered["asset_id"]})
            nova=await call("create_effect",{"size":96,"frames":16,"spec":{"name":"Amethyst nova","seed":88,"layers":[{"id":"halo","kind":"ring","radius":.25,"palette":["#552080","#BB77FF"]},{"id":"core","kind":"orb","radius":.12,"blend":"add","palette":["#944AFF","#FFFFFF"]},{"id":"sparks","kind":"particles","count":70,"radius":.03,"speed":.55,"palette":["#663399","#DDBBFF"]},{"id":"arc","kind":"arc","radius":.28,"spread":160,"spin":270}]}})
            vid=nova["asset_id"]
            await call("inspect_effect",{"asset_id":vid})
            revision=await call("edit_effect",{"asset_id":vid,"upsert":[{"id":"core","radius":.18}],"size":96,"frames":16})
            image=await session.call_tool("preview_effect",{"asset_id":revision["asset_id"],"times":[.2,.5,.8],"layer_id":"core"})
            assert not image.isError and any(c.type=="image" for c in image.content)
            await call("review_asset",{"asset_id":revision["asset_id"]})
            assets=await call("list_assets",{"limit":50})
            assert len(assets["assets"])>=10
    manifest={"mode":"scripted","client":"Python MCP SDK","model":"none","tasks":{
        "design":{"base":cid,"revision":design_revision_id},
        "motion":{"character":mage,"draft":mid,"revision":rid,"clip":rendered["asset_id"]},
        "effect":{"base":vid,"revision":revision["asset_id"]}},
        "notes":"Deterministic integration baseline, not a live LLM run."}
    (root/"benchmark-manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    (root/"scenario-report.json").write_text(json.dumps({"mode":"scripted MCP client, no LLM","calls":calls},indent=2),encoding="utf-8")

if __name__=="__main__":
    asyncio.run(main())
