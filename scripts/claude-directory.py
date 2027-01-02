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

data = out / "skills" / "olimpia" / "references" / "data.md"
data.write_text(data.read_text().replace("${process.env.EMAIL_API_KEY}", "YOUR_EMAIL_API_KEY"))

readme = (root / "README.md").read_text()
examples = re.search(r"## Try it\n.*?(?=\n## )", readme, re.S).group(0)
(out / "README.md").write_text(
    f"""# Olimpia

Deploy and operate apps, Postgres, Redis, buckets, email and domains on [Olimpia](https://olimpia.dev), the cloud platform in Buenos Aires.

The plugin has the Olimpia MCP server (`https://api.olimpia.dev/mcp`, sign-in with OAuth) and the `olimpia` skill, with the workflows to deploy, connect databases, read logs and fix failed builds. It needs an Olimpia account.

{examples}
## What its tools can do

The tools act on the user's Olimpia team, with the permissions the user gave when signing in. Besides reading, they can:

- **Publish.** Put an app on the internet with its own address, release a new version, go back to a previous one, install an open-source tool from the catalog, and add or remove a custom domain. A release replaces the version that visitors see.
- **Delete.** Delete an app, a database, a Redis, a bucket, an email domain or an environment that is not production, with all its data. This cannot be undone. They can also turn off scheduled backups, and drop a database extension or a replication publication, slot or user.
- **Change data and settings.** Write to a database with SQL, including deleting rows and tables, and change an app's settings and environment variables.
- **Change access.** Make a database, a Redis or a bucket reachable from the internet or private again, give an app the credentials of a database, and create a replication user for a database. They can show the user the passwords and keys of their own resources. They cannot invite people or change who is in the team.
- **Send data out.** Save database backups on a schedule to an Olimpia bucket or to an external S3 bucket that the user names. They can set up a domain so that the user's apps send email, but no tool sends an email or a message.
- **Spend.** No tool pays, buys credit, or changes the plan or the card. Apps and databases that are created use the plan or credit of the account and, on paid plans, count towards the monthly bill.

## Safety

Reading and changing data are separate tools, and every tool that changes something is marked as such, so Claude can ask before using it.

These actions also need the exact name of the resource, given by the user, or the server refuses them: deleting an app, a resource or an environment, writing to a database, making a resource public, giving an app the credentials of a resource, creating an app from a Docker image, changing the repository, branch or image of an app, turning off backups, sending backups to an external bucket, and dropping a database extension or any part of its replication.

Releasing, going back to a previous version, changing environment variables and removing a custom domain do not ask for the name.

The connection can be revoked at any time from Account → Agents & tokens.

## Data

- The MCP server at `api.olimpia.dev` receives the operations and their parameters, runs them on the user's team and records the activity for one year. It does not receive the conversation.
- To deploy a local folder, the skill has the command that packs it and sends it to Olimpia's object storage (`t3.storage.dev`), to a signed URL that expires in 15 minutes. The server only provides that URL, and the skill runs no command that comes from it.
- What the user creates (apps, databases, files) is stored until they delete it.

## Links

- Documentation: https://docs.olimpia.dev/en/agentes
- Privacy: https://olimpia.dev/en/privacy
- Terms: https://olimpia.dev/en/terms
- Contact: hola@olimpia.dev
"""
)
for path in out.rglob("*.md"):
    text = path.read_text()
    assert not any(word in text for word in ("api.md", "`login`", "command_git", "command_tar")), path
