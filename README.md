# Mistral Vibe ACP for Hermes Agent

A community model provider that uses the local Mistral Vibe CLI over Agent Client Protocol (ACP). Hermes owns the conversation, structured tool calls, approvals, execution and streaming display. This is an independent integration, not endorsed by Mistral or Nous Research. It does not use the separate `mistral-vibe` HTTP plugin.

## Install

Requires Hermes Agent **0.23.4 or newer**, `uv`, and **Mistral Vibe 2.24.5**. The release was tested on macOS. Install and sign in to Vibe first:

```sh
uv tool install mistral-vibe==2.24.5
vibe --setup
hermes plugins install Thorballer/hermes-mistral-acp --enable
```

Select **Mistral Vibe (ACP)** in `/model`, or use `hermes -z 'Reply with OK.' --provider mistral-acp -m deepseek-v4-1-flash-1017`. Model choices are Mistral Large 4, GLM 5.3, GLM 5.3 Flash, and DeepSeek V4.1 Flash, subject to Vibe's session model configuration and your Mistral account. Use the Vibe CLI to configure models not offered by its default installation; the plugin will reject an unavailable model rather than silently switch. Aliases: `large`, `glm`, `glm-flash`, and `deepseek`.

## Security, privacy and compatibility

- Each request is sent over stdio to an installed Vibe subprocess. Vibe itself reads its own configuration and sign-in, and its backend makes the inference calls to Mistral. This plugin does not open Vibe's credential files or the system keychain directly; nothing is copied into Hermes's credential pool. The process does not inherit a Hermes `MISTRAL_API_KEY`. A separately configured Vibe account or API key is controlled by Vibe.
- A version-checked Python shim changes behavior only inside the launched Vibe process. It uses Vibe's session override layer for model selection, disables Vibe prompt execution on this transport, and disables Vibe tools, connectors and optional telemetry in the child. Neither installed Vibe code nor its saved config is edited. If the required version is missing, the plugin fails closed.
- Warm workers are reused only in the local launch profile and separated by model and workspace. Hosted, foreign-profile, and unbound multiplex requests fail closed rather than using the launch user's account. The pool is bounded; idle workers expire after five minutes. No silent fallback to HTTP or the stock Vibe coding loop. Text and function calls are supported; image inputs are not.
- **Billing is not guaranteed.** Vibe handles authentication and inference. Hermes token counts do not establish the credit bucket charged; confirm usage with Mistral before relying on a subscription allowance.

## Development

This provider builds on Hermes's shared `ACPClient`. Run `PYTHONPATH=/path/to/hermes-agent python3 -m unittest discover -p 'test_*.py'` and `hermes plugins validate "$PWD" --install-deps`. Compatibility with Vibe is pinned because the subprocess shim uses its Python runtime internals.
