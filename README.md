# Claude + NetBox Agent

A natural language CLI for querying your NetBox infrastructure. Ask questions in plain English — the agent uses Claude (via Portkey/ADI Hub) and a local MCP server to fetch live data from your NetBox instance.

## How it works

```
You (natural language)
       ↓
claude_netbox_agent.py   ← Claude via Portkey/ADI Hub
       ↓
netbox_mcp_server.py     ← FastMCP server wrapping NetBox REST API
       ↓
Your NetBox instance
```

## Prerequisites

- Python 3.10+
- A running NetBox instance with API access
- A [Portkey](https://portkey.ai) API key (used to route to Claude via ADI Hub)

## Setup

**1. Clone and install dependencies**

```bash
git clone <repo-url>
cd netbox_agent
pip install -r requirements.txt
```

**2. Configure environment**

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
PORTKEY_API_KEY=your_portkey_api_key_here
NETBOX_URL=http://your-netbox-instance.example.com
NETBOX_TOKEN=your_netbox_api_token_here
```

- `PORTKEY_API_KEY` — from your Portkey dashboard
- `NETBOX_URL` — base URL of your NetBox instance (no trailing slash)
- `NETBOX_TOKEN` — NetBox API token (Settings → API Tokens in NetBox)

**3. Run the agent**

```bash
python3 claude_netbox_agent.py
```

## Usage

Once started, type any natural language question about your infrastructure:

```
📝 You: List all active devices in site dc-manila
📝 You: Show me all IP addresses assigned to router-01
📝 You: What VLANs are configured at site hq?
📝 You: List all prefixes in the 10.0.0.0/8 range
📝 You: Give me a summary of all sites and device counts
📝 You: Which devices have no primary IP assigned?
```

Type `quit`, `exit`, or `q` to stop. Press `Ctrl+C` to force quit.

## Available tools

The MCP server exposes these tools to Claude:

| Tool | Description |
|------|-------------|
| `list_devices` | Filter devices by site, role, status, manufacturer, name |
| `get_device` | Full details for a specific device |
| `list_device_interfaces` | All interfaces for a device |
| `list_sites` | All sites, filterable by status/region |
| `list_racks` | Racks by site or status |
| `list_ip_addresses` | IPs filtered by device, prefix, status |
| `list_prefixes` | Subnets/prefixes with utilization |
| `list_vlans` | VLANs by site, group, role, or VLAN ID |
| `list_virtual_machines` | VMs by site, cluster, status |
| `list_cables` | Physical cable connections |
| `list_tenants` | Tenants by group |
| `search_netbox` | Global search across all object types |

## Rate limits

The agent automatically retries on rate limit errors (HTTP 429) with exponential backoff. If you hit persistent limits, wait a few minutes before retrying.

## Project structure

```
netbox_agent/
├── claude_netbox_agent.py   # Main agent — chat loop + Claude integration
├── netbox_mcp_server.py     # FastMCP server — NetBox REST API wrapper
├── requirements.txt
├── .env.example
└── .env                     # Your credentials (never commit this)
```
