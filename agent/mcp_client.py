(
    'Client MCP : lance le serveur SkillGraphMCP (stdio) et appelle sa resource puis son tool.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl

ROOT = Path(__file__).resolve().parent.parent


async def _run(job_id: str, skills: list[str]) -> tuple[dict, dict]:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.skillgraph_mcp"],
        cwd=str(ROOT),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            resource = await session.read_resource(AnyUrl(f"skills://job/{job_id}"))
            job = json.loads(resource.contents[0].text)
            result = await session.call_tool(
                "match_evidence", {"job_id": job_id, "skills_with_evidence": skills}
            )
            gap = json.loads(result.content[0].text)
            return job, gap


def match_via_mcp(job_id: str, skills: list[str]) -> tuple[dict, dict]:
    """Retourne (exigences de l'offre, rapprochement) obtenus via MCP."""
    return asyncio.run(_run(job_id, skills))