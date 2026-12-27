# Olimpia

Deploy and operate apps, Postgres, Redis, buckets, email and domains on [Olimpia](https://olimpia.dev), the cloud platform in Buenos Aires.

The plugin has the Olimpia MCP server (`https://api.olimpia.dev/mcp`, sign-in with OAuth) and the `olimpia` skill, with the workflows to deploy, connect databases, read logs and fix failed builds. It needs an Olimpia account.

## Try it

> Deploy this folder to Olimpia with a Postgres database.

> The last deploy of `web` failed, find out why and fix it.

> Point app.mycompany.com to the `web` app.

> Set up n8n on Olimpia.

## Safety

Reading and changing data are separate tools. Deleting, writing to a database, exposing a resource to the internet and sending backups to an external bucket require the exact resource name as confirmation. The connection can be revoked at any time from Account → Agents & tokens.

- Documentation: https://docs.olimpia.dev/en/agentes
- Privacy: https://olimpia.dev/en/privacy
- Terms: https://olimpia.dev/en/terms
- Contact: hola@olimpia.dev
