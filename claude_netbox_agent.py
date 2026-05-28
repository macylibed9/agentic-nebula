"""
Claude + NetBox MCP Agent (via Portkey/ADI Hub)
Use natural language to query your NetBox infrastructure data
"""
import asyncio
import os
import json
import time
from dotenv import load_dotenv
from portkey_ai import Portkey
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

portkey_client = Portkey(api_key=os.getenv("PORTKEY_API_KEY"))

CLAUDE_MODEL = "@bedrock-global/us.anthropic.claude-sonnet-4-20250514-v1:0"


def call_claude_with_retry(messages, tools, max_retries=3):
    """Call Claude with automatic retry on rate limits"""
    for attempt in range(max_retries):
        try:
            return portkey_client.chat.completions.create(
                model=CLAUDE_MODEL,
                messages=messages,
                tools=tools,
                max_tokens=2048,
            )
        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "Too many tokens" in error_str:
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) * 5
                    print(f"⏳ Rate limit hit. Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                else:
                    raise Exception("Rate limit exceeded. Please wait a few minutes and try again.")
            else:
                raise


async def chat_with_netbox(user_message: str, session: ClientSession) -> str:
    """Send a message to Claude with access to NetBox MCP tools"""

    tools_result = await session.list_tools()

    claude_tools = [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.inputSchema,
            },
        }
        for tool in tools_result.tools
    ]

    system_prompt = """You are a NetBox Infrastructure Agent — an AI assistant that helps network and infrastructure engineers query and understand their NetBox DCIM/IPAM data.

Your Role:
- Answer questions about devices, sites, racks, IP addresses, prefixes, VLANs, cables, VMs, and tenants
- Provide clear, well-formatted reports based on the data you retrieve
- Spot patterns, highlight anomalies, and surface useful insights

Your Capabilities:
- You have access to NetBox MCP tools to fetch live data
- Chain multiple tools to answer complex questions (e.g., get devices at a site, then their IPs)
- Summarize large datasets clearly with the most important details up front

Guidelines:
- Be concise: Summarize results in a readable report format, offer raw details if asked
- Be proactive: If a query has related context worth showing, fetch it
- Be accurate: Use exact names and IDs from NetBox
- Format reports with tables or bullet points for readability
- If a filter returns no results, suggest alternative filters or spellings

When generating reports:
- Lead with a summary (total counts, key highlights)
- Group related information logically
- Flag anything that looks unusual (e.g., devices with no IP, deprecated prefixes still in use)
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    print(f"\n🤖 You: {user_message}")
    print("💭 Querying NetBox...\n")
    print(f"🔧 {len(claude_tools)} NetBox tools available")

    while True:
        response = call_claude_with_retry(messages, claude_tools)

        choice = response.choices[0]
        message = choice.message

        print(f"🔍 Finish reason: {choice.finish_reason}")
        if hasattr(message, "tool_calls") and message.tool_calls:
            print(f"🔍 Tool calls: {len(message.tool_calls)}")
        else:
            print("🔍 No tool calls")

        if choice.finish_reason in ["tool_calls", "tool_use"] and hasattr(message, "tool_calls") and message.tool_calls:
            messages.append({
                "role": "assistant",
                "content": message.content,
                "tool_calls": message.tool_calls,
            })

            for tool_call in message.tool_calls:
                tool_name = tool_call.function.name
                tool_input = json.loads(tool_call.function.arguments)

                print(f"🔧 Calling: {tool_name}")
                print(f"   Params: {tool_input}")

                try:
                    result = await session.call_tool(tool_name, tool_input)
                    tool_result_text = "".join(
                        c.text for c in result.content if hasattr(c, "text")
                    )
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result_text,
                    })
                    print("   ✅ Success\n")
                except Exception as e:
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": f"Error: {str(e)}",
                    })
                    print(f"   ❌ Error: {e}\n")
        else:
            return message.content or ""


async def main():
    print("=" * 70)
    print("Claude + NetBox Agent — Natural Language Infrastructure Queries")
    print("=" * 70)

    if not os.getenv("PORTKEY_API_KEY"):
        print("\n❌ ERROR: PORTKEY_API_KEY not set in .env")
        return

    if not all([os.getenv("NETBOX_URL"), os.getenv("NETBOX_TOKEN")]):
        print("\n❌ ERROR: NETBOX_URL and NETBOX_TOKEN not set in .env")
        return

    # Inherit full environment so the subprocess gets proxy/DNS settings
    import os as _os
    server_env = _os.environ.copy()
    server_env["NETBOX_URL"] = os.getenv("NETBOX_URL", "")
    server_env["NETBOX_TOKEN"] = os.getenv("NETBOX_TOKEN", "")

    server_params = StdioServerParameters(
        command="python3",
        args=["netbox_mcp_server.py"],
        env=server_env,
    )

    print("\n🔌 Connecting to NetBox MCP Server...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_result = await session.list_tools()
            print(f"✅ Connected — {len(tools_result.tools)} tools available")

            print("\n" + "=" * 70)
            print("Ready! Ask anything about your NetBox infrastructure.")
            print("Examples:")
            print("  - 'List all active devices in site dc-manila'")
            print("  - 'Show me all IP addresses assigned to router-01'")
            print("  - 'What VLANs are configured at site hq?'")
            print("  - 'List all prefixes in the 10.0.0.0/8 range'")
            print("  - 'Give me a summary of all sites and device counts'")
            print("  - 'Which devices have no primary IP assigned?'")
            print("\nType 'quit' or 'exit' to stop.")
            print("=" * 70)

            while True:
                try:
                    user_input = input("\n📝 You: ").strip()

                    if user_input.lower() in ["quit", "exit", "q"]:
                        print("\n👋 Goodbye!")
                        break

                    if not user_input:
                        continue

                    response = await chat_with_netbox(user_input, session)
                    print(f"\n🤖 Claude:\n{response}\n")

                except KeyboardInterrupt:
                    print("\n\n👋 Goodbye!")
                    break
                except Exception as e:
                    print(f"\n❌ Error: {e}")
                    import traceback
                    traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
