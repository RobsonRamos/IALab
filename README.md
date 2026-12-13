# IALab

A personal lab for AI experiments and studies.

## Projects

| Project | Description |
| --- | --- |
| [MCP Chat](anthropic/mcp/starter) | Command-line chat with Claude, connected to a document server through the Model Context Protocol (MCP). Python. |

## MCP Chat

### What works

- Chat with Claude in the terminal
- Mention a document with `@`, for example `Tell me about @report.pdf`
- Tools that let Claude read and edit the sample documents, which are kept in memory

`/` commands (MCP prompts) are not implemented yet.

### Running it

You need Python 3.10 to 3.13, [uv](https://github.com/astral-sh/uv) and an Anthropic API key.

1. Go to the project folder:

   ```bash
   cd anthropic/mcp/starter
   ```

2. Create a `.env` file there:

   ```
   CLAUDE_MODEL="claude-sonnet-5-5"
   ANTHROPIC_API_KEY="your-key"
   USE_UV=1
   ```

3. Start the chat:

   ```bash
   uv run main.py
   ```

The `.env` file is ignored by Git. Never commit your API key.

See the [project README](anthropic/mcp/starter/README.md) for setup without uv.
