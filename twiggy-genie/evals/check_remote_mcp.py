"""Verify auth preflight, exact eight-tool contract and typed output schemas."""
import asyncio, httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
API='http://127.0.0.1:8000'; MCP='http://127.0.0.1:8001/mcp'
EXPECTED={'search_restaurants','get_menu','add_to_cart','view_cart','preview_order','place_order','track_order','cancel_order'}
async def main():
    with httpx.Client(timeout=10) as c:
        no=c.post(MCP,json={}); assert no.status_code==401, f'No-token connection should be 401, got {no.status_code}'
        bad=c.post(MCP,headers={'Authorization':'Bearer definitely-invalid'},json={}); assert bad.status_code==401, f'Invalid-token connection should be 401, got {bad.status_code}'
        token=c.post(API+'/api/eval/token',json={'diet':'veg','allergens':[],'city':'Mumbai','budget':500}).json()['token']
    async with streamablehttp_client(MCP,headers={'Authorization':f'Bearer {token}'}) as (read,write,_):
        async with ClientSession(read,write) as session:
            await session.initialize(); result=await session.list_tools()
            names={tool.name for tool in result.tools}
            assert names==EXPECTED, f'Tool contract mismatch: {names}'
            for tool in result.tools:
                assert getattr(tool,'outputSchema',None), f'Missing typed output schema: {tool.name}'
            place=next(t for t in result.tools if t.name=='place_order')
            props=place.inputSchema.get('properties',{})
            assert set(props)=={'confirmation_id'} and place.inputSchema['required']==['confirmation_id'], f'place_order arguments mismatch: {props}'
            print('PASS: no-token and invalid-token connections rejected; valid connection lists exactly 8 typed tools; place_order exposes only confirmation_id.')
if __name__=='__main__': asyncio.run(main())
