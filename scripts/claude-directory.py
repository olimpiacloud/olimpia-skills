import json
import re
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent.parent
out = root / "claude"
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(root / "skills" / "olimpia", out / "skills" / "olimpia")
(out / ".claude-plugin").mkdir()
shutil.copy(root / "assets" / "logo.png", out / ".claude-plugin" / "icon.png")
shutil.copy(root / "LICENSE", out / "LICENSE")
(out / "skills" / "olimpia" / "references" / "api.md").unlink()

manifest = json.loads((root / ".claude-plugin" / "plugin.json").read_text())
manifest["icon"] = "./.claude-plugin/icon.png"
manifest["supportUrl"] = "https://docs.olimpia.dev/en"
(out / ".claude-plugin" / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n")
server = {"mcpServers": {"olimpia": {"type": "http", "url": "https://api.olimpia.dev/mcp"}}}
(out / ".mcp.json").write_text(json.dumps(server, indent=2) + "\n")


def replace(text, pattern, new):
    text, count = re.subn(pattern, lambda _: new, text, count=1, flags=re.S)
    assert count == 1, pattern
    return text


skill = out / "skills" / "olimpia" / "SKILL.md"
text = skill.read_text()
text = replace(
    text,
    r"\*\*Connecting \(Olimpia plugin\)\.\*\*.*?(?=\| Intent \| Tool)",
    "**Connecting.** The server signs in with OAuth: the user authorizes in the browser and chooses the team. If a tool answers `unauthorized`, ask the user to connect Olimpia again from `/mcp` in Claude Code or from the connector's page in Claude. Never ask for passwords or tokens.\n\n",
)
text = replace(text, r"\| Connect \| `login` \|[^\n]*\n", "")
text = replace(text, r"- In the ChatGPT plugin the tools[^\n]*\n", "")
skill.write_text(text)

deploy = out / "skills" / "olimpia" / "references" / "deploy.md"
text = replace(
    deploy.read_text(),
    r"- `command_git`: `git add -A.*?'<url>'`\. It packs",
    "- `command_git`: for a git repository. It packs",
)
deploy.write_text(text)

data = out / "skills" / "olimpia" / "references" / "data.md"
data.write_text(data.read_text().replace("${process.env.EMAIL_API_KEY}", "YOUR_EMAIL_API_KEY"))

readme = (root / "README.md").read_text()
examples = re.search(r"## Try it\n.*?(?=\n## )", readme, re.S).group(0)
(out / "README.md").write_text(
    f"""# Olimpia

Deploy and operate apps, Postgres, Redis, buckets, email and domains on [Olimpia](https://olimpia.dev), the cloud platform in Buenos Aires.

The plugin has the Olimpia MCP server (`https://api.olimpia.dev/mcp`, sign-in with OAuth) and the `olimpia` skill, with the workflows to deploy, connect databases, read logs and fix failed builds. It needs an Olimpia account.

{examples}
## Safety

Reading and changing data are separate tools. Deleting, writing to a database, exposing a resource to the internet and sending backups to an external bucket require the exact resource name as confirmation. The connection can be revoked at any time from Account → Agents & tokens.

## Data

- The MCP server at `api.olimpia.dev` receives the operations and their parameters, runs them on the user's team and records the activity for one year. It does not receive the conversation.
- To deploy a local folder, the upload command sends the code to Olimpia's object storage (`t3.storage.dev`) with a signed URL that expires in 15 minutes.
- What the user creates (apps, databases, files) is stored until they delete it.

## Links

- Documentation: https://docs.olimpia.dev/en/agentes
- Privacy: https://olimpia.dev/en/privacy
- Terms: https://olimpia.dev/en/terms
- Contact: hola@olimpia.dev
"""
)
for path in out.rglob("*.md"):
    assert "api.md" not in path.read_text() and "`login`" not in path.read_text(), path
